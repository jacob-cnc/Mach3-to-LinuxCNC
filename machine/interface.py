"""Backend contract between the mill GUI and the machine layer.

Derived from the Industry CAM ``hal/interface.py`` pattern (poll, then read an
immutable snapshot) and the mill prototype's ``machine/`` package, rebuilt for
docs/software-interface.md revision A:

* Every snapshot carries operating mode, freshness, a sequence number, the
  machine state and a fault reason.
* Every command gets a unique request ID and an explicit ACCEPTED, REJECTED
  or TIMED_OUT result. Nothing is retried on reconnect.
* Missing, stale or faulted mandatory status blocks commands. Absent data is
  never read as permissive.
* The GUI addresses logical register IDs only (machine/signals.py).
* All lengths are inches, velocities in/s, feeds in/min.
"""

from __future__ import annotations

import itertools
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional

from machine.cycle import ProgramState
from machine.jog import JogMode
from machine.signals import MANDATORY_STATUS

AXIS_LETTERS = ("X", "Y", "Z")


class OperatingMode(Enum):
    """Explicitly selected at launch. Never inferred, never changed at run time."""
    OFFLINE = "offline"   # Python mock, no LinuxCNC, no HAL
    SIM = "sim"           # LinuxCNC simulation profile, no Mesa hardware
    LIVE = "live"         # real machine


class Freshness(Enum):
    FRESH = "fresh"
    STALE = "stale"       # updates stopped arriving
    MISSING = "missing"   # never received / disconnected


class PowerState(Enum):
    ESTOP = "estop"
    OFF = "off"
    ON = "on"


class CommandStatus(Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    TIMED_OUT = "timed_out"


@dataclass(frozen=True)
class CommandResult:
    request_id: str
    command: str
    status: CommandStatus
    reason: str = ""

    @property
    def ok(self) -> bool:
        return self.status is CommandStatus.ACCEPTED


@dataclass(frozen=True)
class StatusInput:
    """A status input (I09, I14-I17): separate presence, freshness, health.

    healthy is None when the value is unknown. Only healthy=True permits.
    """
    present: bool = False
    fresh: bool = False
    healthy: Optional[bool] = None

    @property
    def permits(self) -> bool:
        return self.present and self.fresh and self.healthy is True

    def describe(self) -> str:
        if not self.present:
            return "missing"
        if not self.fresh:
            return "stale"
        if self.healthy is None:
            return "unknown"
        return "ok" if self.healthy else "fault"


@dataclass(frozen=True)
class ProbeInput:
    """Optional measuring device (I12 work probe, I13 tool setter)."""
    present: bool = False
    selected: bool = False
    active: Optional[bool] = False  # None if configured but unreadable


@dataclass(frozen=True)
class ProbeResult:
    """Outcome of the last probe cycle (machine/probing.py)."""
    request_id: str
    ok: bool                       # the slow pass touched
    machine_in: tuple = ()         # LinuxCNC probed position, machine inches
    error: str = ""
    contacts: tuple = ()           # bore: +X, -X, +Y, -Y contacts, WORK inches


@dataclass(frozen=True)
class OverrideChannel:
    """Panel override: what the operator asked for and what is applied."""
    requested: Optional[float] = None   # fraction, None if no valid reading
    applied: Optional[float] = 1.0  # None when controller readback is unavailable
    valid: bool = False
    stale: bool = False


@dataclass(frozen=True)
class PanelState:
    """Fixed 7I73 panel as the backend sees it (P00-P06, I10, I11)."""
    wheel_counts: tuple[int, int, int] = (0, 0, 0)
    knob_detent: Optional[int] = None    # P06 code, None = invalid/absent/settling
    knob_state: str = "invalid"          # ok | settling | invalid (panel decode)
    jog_mode: JogMode = JogMode.INCREMENTAL
    pending_jog_mode: Optional[JogMode] = None
    jog_block_reason: str = ""
    feed: OverrideChannel = field(default_factory=OverrideChannel)
    spindle: OverrideChannel = field(default_factory=OverrideChannel)
    rapid: OverrideChannel = field(default_factory=OverrideChannel)
    rapid_code: Optional[int] = None
    rapid_state: str = "invalid"
    start_pressed: bool = False
    pause_pressed: bool = False
    connected: bool = False


@dataclass(frozen=True)
class AxisState:
    machine_in: float = 0.0
    work_in: float = 0.0
    homed: bool = False
    moving: bool = False
    velocity_in_s: float = 0.0
    # The axis limit switch is made (OEM manual: two per axis, one shared
    # input, also used for homing). None when the backend cannot tell.
    on_limit: Optional[bool] = None
    following_error_in: Optional[float] = None
    following_peak_in: Optional[float] = None


@dataclass(frozen=True)
class Diagnostic:
    """Read-only quantity for diagnostics: commanded and measured separately."""
    commanded: object = None
    measured: object = None
    units: str = ""


WCS_NAMES = ("G54", "G55", "G56", "G57", "G58", "G59", "G59.1", "G59.2", "G59.3")
TOOL_NUMBER_MAX = 99999
TOOL_Z_LIMIT_IN = 10.0          # sanity bound for a tool length entry
TOOL_DIAMETER_MAX_IN = 2.0      # 3040 spindle collets are far smaller


@dataclass(frozen=True)
class ToolEntry:
    """One mill tool. Lengths in inches (machine units)."""
    number: int
    z_offset_in: float = 0.0
    diameter_in: float = 0.0
    comment: str = ""


def tool_entry_problem(t: ToolEntry) -> str:
    """Why a tool entry is not acceptable ('' = ok). Shared by every backend."""
    if not isinstance(t.number, int) or not 1 <= t.number <= TOOL_NUMBER_MAX:
        return f"tool number must be 1-{TOOL_NUMBER_MAX}"
    if not abs(t.z_offset_in) <= TOOL_Z_LIMIT_IN:
        return f"length offset beyond +/-{TOOL_Z_LIMIT_IN:g} in"
    if not 0.0 <= t.diameter_in <= TOOL_DIAMETER_MAX_IN:
        return f"diameter must be 0-{TOOL_DIAMETER_MAX_IN:g} in"
    if any(c in t.comment for c in "\x00\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029;"):
        return "comment may not contain NUL, line breaks or ';'"
    return ""


@dataclass(frozen=True)
class HalPin:
    """One pin of the GUI's HAL component, for read-only diagnostics."""
    name: str
    type: str
    direction: str
    bound: bool            # linked to the HAL signal of the same name
    value: object = None


@dataclass(frozen=True)
class OffsetTable:
    """Work offsets G54-G59.3 (index 0-8), G92 and the active tool length.

    ``wcs_live[i]`` is True when row i comes straight from the controller's
    status (the active system). Other rows can come from the parameter file,
    which LinuxCNC rewrites when the interpreter re-synchronises.
    """
    wcs: tuple = tuple((0.0, 0.0, 0.0) for _ in WCS_NAMES)
    wcs_live: tuple = tuple(False for _ in WCS_NAMES)
    active_index: int = 0
    g92: tuple = (0.0, 0.0, 0.0)
    tool_length_in: float = 0.0
    rotation_deg: float = 0.0
    source_note: str = ""
    wcs_available: tuple = tuple(True for _ in WCS_NAMES)


DRY_RUN_LIFT_MIN_IN = 0.25      # docs/dry-run-design.md Q2
DRY_RUN_LIFT_MAX_IN = 2.5
DRY_RUN_LIFT_DEFAULT_IN = 1.0


@dataclass(frozen=True)
class DryRunState:
    """What HAL reports about the air-cut mode (docs/dry-run-design.md 6).

    Every field is the *applied* state read back from HAL, never the GUI's
    request. ``available`` is False when the profile has no dry-run wiring.
    """
    available: bool = False
    active: bool = False             # HAL dry-run-active
    lift_in: float = 0.0             # applied Z external offset, inches
    spindle_inhibited: bool = False  # spindle outputs held off by HAL
    limited: bool = False            # external offset clamped at a soft limit


@dataclass(frozen=True)
class MachineSnapshot:
    mode: OperatingMode
    sequence: int = 0
    timestamp: float = 0.0
    connected: bool = False
    freshness: Freshness = Freshness.MISSING
    power: PowerState = PowerState.ESTOP
    program_state: ProgramState = ProgramState.NOT_READY
    fault_reason: str = ""
    axes: tuple[AxisState, AxisState, AxisState] = (AxisState(), AxisState(), AxisState())
    work_offset_in: tuple[float, float, float] = (0.0, 0.0, 0.0)
    active_wcs: str = "G54"
    program_units: str = "G20"          # interpreter G20/G21, independent of display
    program_file: str = ""
    program_line: int = 0
    single_block: bool = False
    current_feed_in_min: float = 0.0
    spindle_rpm_cmd: float = 0.0
    spindle_dir: int = 0                # -1 rev, 0 stop, 1 fwd
    # Coolant the interpreter has been asked for (M7/M8/M9). Review D: both
    # pumps are manual and nothing is wired, so this is never pump state.
    flood_requested: bool = False       # M8
    mist_requested: bool = False        # M7
    tool: int = 0
    tools: tuple = ()                   # ToolEntry, sorted by number
    tool_change_request: Optional[int] = None   # tool LinuxCNC waits for (M6), else None
    offsets: OffsetTable = field(default_factory=OffsetTable)
    hal_pins: tuple = ()                # HalPin; empty when there is no HAL (offline)
    statuses: dict = field(default_factory=dict)      # ID -> StatusInput
    probes: dict = field(default_factory=dict)        # "I12"/"I13" -> ProbeInput
    probe_busy: bool = False                           # a probe cycle is running
    probe_select: int = 0                              # R17: 0 none, 1 I12, 2 I13
    limits_overridden: bool = False     # override active: power on and jog off a switch only
    probe_result: Optional[ProbeResult] = None         # the last finished cycle
    panel: PanelState = field(default_factory=PanelState)
    diagnostics: dict = field(default_factory=dict)   # ID -> Diagnostic
    pending_start_request: int = 0      # increments on each idle Start press
    messages: tuple = ()                # operator messages since last poll
    tool_source_warning: str = ""
    dry_run: DryRunState = field(default_factory=DryRunState)

    @property
    def all_homed(self) -> bool:
        return all(a.homed for a in self.axes)

    @property
    def at_rest(self) -> bool:
        return not any(a.moving for a in self.axes)


# ---------------------------------------------------------------------------
# Command gating, shared by every backend so mock and live reject identically.
# ---------------------------------------------------------------------------

def link_block_reason(s: MachineSnapshot) -> str:
    if not s.connected:
        return "not connected"
    if s.freshness is not Freshness.FRESH:
        return f"machine data {s.freshness.value}"
    return ""


def status_block_reason(s: MachineSnapshot) -> str:
    for sid in MANDATORY_STATUS:
        st = s.statuses.get(sid)
        if st is None:
            return f"{sid} missing"
        if not st.permits:
            return f"{sid} {st.describe()}"
    return ""


def absent_panel_limit_reason(s: MachineSnapshot) -> str:
    """The initial profile has no way to jog off a switch."""
    if s.panel.knob_state != "absent":
        return ""
    made = "/".join(l for l, a in zip(AXIS_LETTERS, s.axes) if a.on_limit)
    issues = []
    if made:
        issues.append(f"{made} limit switch made")
    if s.limits_overridden:
        issues.append("limit override active")
    if not issues:
        return ""
    return (", ".join(issues) + ". Stop. Recovery requires review. "
            "This profile has no handwheels.")


def motion_block_reason(s: MachineSnapshot) -> str:
    """Why any motion-producing command must be refused ('' = permitted)."""
    return (link_block_reason(s) or status_block_reason(s)
            or absent_panel_limit_reason(s)
            or ("E-stop active" if s.power is PowerState.ESTOP else "")
            or ("machine off" if s.power is PowerState.OFF else "")
            or ((s.fault_reason or "program fault") if s.program_state is ProgramState.FAULTED else ""))


def tool_change_confirm_block_reason(s: MachineSnapshot,
                                     expected: Optional[int]) -> str:
    """Why a tool change may not be confirmed now ('' = permitted)."""
    r = link_block_reason(s) or status_block_reason(s)
    if r:
        return r
    if s.tool_change_request is None:
        return "no tool change requested"
    if expected is None:
        return "no tool change prompt to confirm"
    if expected != s.tool_change_request:
        return (f"T{s.tool_change_request} is requested now, not T{expected}: "
                "check the prompt again")
    if s.spindle_dir != 0:
        return "spindle is commanded on: stop it before changing the tool"
    return ""


def table_edit_block_reason(s: MachineSnapshot) -> str:
    """Why the tool table may not be edited now ('' = permitted)."""
    r = link_block_reason(s)
    if r:
        return r
    if s.program_state in (ProgramState.RUNNING, ProgramState.PAUSED,
                           ProgramState.STEP_WAIT):
        return "program active"
    if s.tool_change_request is not None:
        return f"tool change to T{s.tool_change_request} waiting for the operator"
    if s.probe_busy:
        return "probe cycle running"
    return ""


def manual_block_reason(s: MachineSnapshot) -> str:
    """Why manual jogging / MDI is refused ('' = permitted)."""
    r = motion_block_reason(s)
    if r:
        return r
    if s.program_state in (ProgramState.RUNNING, ProgramState.PAUSED,
                           ProgramState.STEP_WAIT):
        return "program active"
    if s.tool_change_request is not None:
        return f"tool change to T{s.tool_change_request} waiting for the operator"
    if s.probe_busy:
        return "probe cycle running"
    return ""


def home_block_reason(s: MachineSnapshot) -> str:
    """Home All needs every switch released: found in SIM, homing with X on
    its switch faults when Z (homed first) moves and X's limit is enforced."""
    r = link_block_reason(s)
    if r:
        return r
    made = "".join(l for l, a in zip(AXIS_LETTERS, s.axes) if a.on_limit)
    if reason := absent_panel_limit_reason(s):
        return reason
    if made:      # named first: it is the reason power is off, and the way out
        return f"{made} limit switch made: override limits and jog off it first"
    return manual_block_reason(s)


def override_limits_block_reason(s: MachineSnapshot) -> str:
    """Only meaningful (and only accepted) while a limit switch is made."""
    r = link_block_reason(s)
    if r:
        return r
    if s.power is PowerState.ESTOP:
        return "E-stop active"
    if reason := absent_panel_limit_reason(s):
        return reason
    if not any(a.on_limit for a in s.axes):
        return "no limit switch is made"
    if s.program_state in (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT):
        return "program active"
    return ""


def mdi_block_reason(s: MachineSnapshot) -> str:
    """Require a referenced XYZ frame for MDI and its setup shortcuts."""
    r = manual_block_reason(s)
    if r:
        return r
    if len(s.axes) != 3 or not s.all_homed:
        return "machine not homed"
    return ""


def touch_off_block_reason(s: MachineSnapshot) -> str:
    """Why a touch-off (G10 L20, relative to the current position) is refused.
    Found in SIM: accepted mid-move, it stored wherever the axes happened to be."""
    r = mdi_block_reason(s)
    if r:
        return r
    if not s.at_rest:
        return "axes moving: touch off when they have stopped"
    return ""


# ---------------------------------------------------------------------------
# Backend base class
# ---------------------------------------------------------------------------

class MachineBackend(ABC):
    """Abstract backend. Call ``poll()`` from one GUI timer, then read
    ``snapshot``. Commands return a CommandResult immediately."""

    _ids = itertools.count(1)

    def __init__(self, mode: OperatingMode) -> None:
        self.mode = mode
        self.command_log: list[tuple[float, CommandResult, str]] = []
        self._log_listeners: list[Callable[[CommandResult, str], None]] = []

    # -- state -----------------------------------------------------------
    @property
    @abstractmethod
    def snapshot(self) -> MachineSnapshot: ...

    @abstractmethod
    def poll(self) -> MachineSnapshot: ...

    @abstractmethod
    def poll_failed(self, reason: str) -> MachineSnapshot:
        """Revoke the current connection and publish missing data without polling."""

    def close(self) -> None:
        """Release resources. Must leave the machine no less safe."""

    def controller_files(self):
        """The controller's INI settings (machine.linuxcnc_files.IniFiles) when
        attached to LinuxCNC, else None. Used to check programs with the real
        interpreter; read-only."""
        return None

    # -- compound jog (machine/compound.py) --------------------------------
    def compound_unavailable_reason(self) -> str:
        """Why this backend cannot route compound counts ('' = it can)."""
        return "compound jog is not available in this mode"

    def set_compound_route(self, axes: tuple) -> CommandResult:
        """Route compound counts to ``axes`` (axis indices) in place of their
        wheels; () returns every axis to its own wheel. The switch must not
        move anything: counts change only while wheel jogging is held off."""
        why = self.compound_unavailable_reason()
        return self._finish("set_compound_route", ",".join(map(str, axes)),
                            CommandStatus.REJECTED if why else CommandStatus.ACCEPTED, why)

    def set_compound_counts(self, totals: tuple) -> None:
        """Cumulative compound jog counts for X, Y, Z since the route started."""

    def compound_settling(self) -> bool:
        """True while a route switch is still holding wheel jogging off; the
        compound engine must not start (its counts would be absorbed)."""
        return False

    def jog_scale_in(self):
        """Wheel jog scale motion applies now (inches per count), or None when
        this backend cannot read it (the mock applies the machine/jog.py table)."""
        return None

    # -- request plumbing --------------------------------------------------
    def _new_id(self) -> str:
        return f"{self.mode.value[:3]}-{next(self._ids):05d}"

    def add_log_listener(self, fn: Callable[[CommandResult, str], None]) -> None:
        self._log_listeners.append(fn)

    def _finish(self, command: str, args: str, status: CommandStatus,
                reason: str = "") -> CommandResult:
        res = CommandResult(self._new_id(), command, status, reason)
        self.command_log.append((time.time(), res, args))
        # The action has already completed. A broken display must not
        # change the result, trigger a retry or starve another observer.
        for fn in tuple(self._log_listeners):
            try:
                fn(res, args)
            except Exception as exc:  # noqa: BLE001 - isolate each observer
                logging.getLogger(__name__).error(
                    "Command listener failed for %s (%s)", res.request_id, type(exc).__name__)
        return res

    def _run(self, command: str, args: str, block: str,
             action: Callable[[], Optional[str]]) -> CommandResult:
        """Gate then execute. ``action`` returns None/'' on success, a reason
        string on rejection, or raises TimeoutError."""
        if block:
            return self._finish(command, args, CommandStatus.REJECTED, block)
        try:
            why = action()
        except TimeoutError as e:
            return self._finish(command, args, CommandStatus.TIMED_OUT, str(e) or "timeout")
        if why:
            return self._finish(command, args, CommandStatus.REJECTED, why)
        return self._finish(command, args, CommandStatus.ACCEPTED)

    # -- commands (each returns CommandResult) -----------------------------
    @abstractmethod
    def estop(self) -> CommandResult: ...
    @abstractmethod
    def estop_reset(self) -> CommandResult: ...
    @abstractmethod
    def machine_on(self) -> CommandResult: ...
    @abstractmethod
    def machine_off(self) -> CommandResult: ...
    @abstractmethod
    def home_all(self) -> CommandResult: ...
    @abstractmethod
    def override_limits(self) -> CommandResult:
        """Recovery after a limit trip: allow power on and jogging off the
        switch. LinuxCNC clears it once the switch releases."""
    @abstractmethod
    def set_jog_mode(self, mode: JogMode) -> CommandResult: ...
    @abstractmethod
    def mdi(self, command: str) -> CommandResult: ...
    @abstractmethod
    def touch_off(self, axis: int, value_in: float) -> CommandResult: ...
    @abstractmethod
    def spindle(self, direction: int, rpm: float) -> CommandResult: ...
    @abstractmethod
    def load_program(self, path: str) -> CommandResult: ...
    @abstractmethod
    def run_program(self, start_request: int) -> CommandResult: ...
    @abstractmethod
    def abort(self) -> CommandResult: ...
    @abstractmethod
    def set_single_block(self, on: bool) -> CommandResult: ...
    @abstractmethod
    def probe_cycle(self, kind: str, settings=None) -> CommandResult:
        """Run a probing cycle (machine/probing.py). ``kind``: "work" is the
        Z-surface cycle with the work probe; "tool" (setter) is not built."""

    def probe_config(self):
        """The optional measuring devices this controller has (ProbeConfig)."""
        from machine.probing import ProbeConfig
        return ProbeConfig()

    def set_dry_run(self, on: bool, lift_in: float = 0.0) -> CommandResult:
        """Arm (``on``) or disarm the air-cut mode: Z external offset of
        ``lift_in`` inches and spindle outputs held off, both in HAL. Only
        while idle; disarming is always allowed. Profiles without the HAL
        wiring refuse arming."""
        if not on:
            return self._finish("set_dry_run", "off", CommandStatus.ACCEPTED, "")
        return self._finish("set_dry_run", f"{lift_in:.4f}", CommandStatus.REJECTED,
                            "dry run is not available in this profile")

    # -- tools and offsets ---------------------------------------------------
    @abstractmethod
    def set_tool(self, entry: ToolEntry) -> CommandResult:
        """Add or replace one tool table entry (no program may be active)."""
    @abstractmethod
    def delete_tool(self, number: int) -> CommandResult: ...
    @abstractmethod
    def change_tool(self, number: int) -> CommandResult:
        """Manual tool change: M6 T<n> then G43 (length compensation on)."""
    @abstractmethod
    def confirm_tool_change(self, expected: int) -> CommandResult:
        """Operator confirms tool ``expected`` is in the spindle. Refused
        unless that is the tool being requested now (R14 review)."""
    @abstractmethod
    def select_wcs(self, name: str) -> CommandResult: ...
    @abstractmethod
    def set_work_offset(self, name: str, values_in: dict) -> CommandResult:
        """G10 L2 for one system; values_in maps axis index -> inches."""
    @abstractmethod
    def clear_g92(self) -> CommandResult: ...
