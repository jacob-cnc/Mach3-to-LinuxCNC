"""Probing with the work probe (register I12): Z surface and single X/Y
edges, SIM only for now.

The cycle itself runs inside LinuxCNC as one MDI call of the subroutine
``mill_probe`` (config/sim/subroutines/mill_probe.ngc): fast search along one
axis, back off, slow measure, retract. One call means the interpreter sequences the
moves, not GUI timing. It uses G38.3 and checks the result itself, so it can
restore the modal state before it aborts on "no contact". Values are passed in
the interpreter's current units; the subroutine does not change units.

The GUI then shows the MEASURED machine position separately from the
PROPOSED work offset, and only an explicit Apply writes the offset (PR2).

Device selection (PROJECT_PLAN PR1): both devices reach motion's single probe
input. Until the HAL selects one device per cycle (request R17), the GUI
refuses to start when either device already reads contact, and the snapshot
names which device tripped so an unexpected one can be reported.

Nothing here is released for the machine: LIVE is refused until PR1-PR5.
"""

from __future__ import annotations

import configparser
import math
from dataclasses import dataclass, replace
from typing import Optional

from machine.cycle import ProgramState
from machine.interface import MachineSnapshot, OperatingMode, PowerState, ProbeResult  # noqa: F401

WORK_PROBE = "I12"
TOOL_SETTER = "I13"
SUBROUTINE = "mill_probe"


@dataclass(frozen=True)
class ProbeSettings:
    """Cycle parameters, inches and inches per minute."""
    search_in: float = 1.0
    fast_in_min: float = 10.0
    slow_in_min: float = 1.0
    latch_in: float = 0.05
    retract_in: float = 0.10

    LIMITS = {                       # (min, max) accepted for each field
        "search_in": (0.05, 3.0),
        "fast_in_min": (1.0, 30.0),
        "slow_in_min": (0.1, 5.0),
        "latch_in": (0.01, 0.25),
        "retract_in": (0.02, 1.0),
    }

    # Boss and corner cycles only (Codex clearance rules); None otherwise.
    outside: Optional["Outside"] = None

    def problem(self) -> str:
        for name, (lo, hi) in self.LIMITS.items():
            v = getattr(self, name)
            if not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
                return f"{name.replace('_in_min', ' feed').replace('_in', '')} must be " \
                       f"{lo:g} to {hi:g}"
        if self.slow_in_min > self.fast_in_min:
            return "slow feed must not exceed the fast feed"
        if self.latch_in >= self.search_in:
            return "back-off must be shorter than the search distance"
        return ""


@dataclass(frozen=True)
class ProbeConfig:
    """[PROBE] section of the controller INI."""
    work_probe: bool = False
    tool_setter: bool = False
    work_probe_tool: Optional[int] = None
    # Tool setter (proposal, see the handoff): where it is and its reference.
    setter_xy: Optional[tuple] = None      # machine X, Y over the setter (in)
    setter_zero_z: Optional[float] = None  # machine Z at which a zero-length tool
                                           # (the gauge line itself) would trip
    setter_search_in: float = 2.0          # search down from the top of Z travel
    # Calibration (R18): a reference tool of known length, same section.
    setter_ref_tool: Optional[int] = None
    setter_ref_length: Optional[float] = None


def read_probe_config(ini_path: str) -> ProbeConfig:
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cp.read(ini_path)
    except configparser.Error:
        return ProbeConfig()

    def flag(key):
        return cp.get("PROBE", key, fallback="0").strip().lower() in ("1", "yes", "true")
    try:
        tool = cp.getint("PROBE", "WORK_PROBE_TOOL", fallback=0) or None
    except ValueError:
        tool = None

    def num(key):
        try:
            v = cp.getfloat("PROBE", key)
        except (configparser.Error, ValueError):
            return None
        return v if math.isfinite(v) else None
    x, y = num("SETTER_X"), num("SETTER_Y")
    try:
        ref = cp.getint("PROBE", "SETTER_REF_TOOL", fallback=0) or None
    except ValueError:
        ref = None
    ref_len = num("SETTER_REF_LENGTH")
    return ProbeConfig(flag("WORK_PROBE"), flag("TOOL_SETTER"), tool,
                       (x, y) if x is not None and y is not None else None,
                       num("SETTER_ZERO_Z"), num("SETTER_SEARCH") or 2.0,
                       ref, ref_len if ref_len is not None and ref_len > 0 else None)


@dataclass(frozen=True)
class Cycle:
    key: str
    label: str
    axis: int                  # 0 X, 1 Y, 2 Z
    direction: int             # +1 or -1: the direction of the search move

    @property
    def letter(self) -> str:
        return "XYZ"[self.axis]


CYCLES = {c.key: c for c in (
    Cycle("z_down", "Z surface (down)", 2, -1),
    Cycle("x_plus", "X edge, probing toward +X", 0, +1),
    Cycle("x_minus", "X edge, probing toward -X", 0, -1),
    Cycle("y_plus", "Y edge, probing toward +Y", 1, +1),
    Cycle("y_minus", "Y edge, probing toward -Y", 1, -1),
)}
ALIASES = {"work": "z_down"}


def cycle_for(kind: str) -> Optional[Cycle]:
    return CYCLES.get(ALIASES.get(kind, kind))


def call_line(settings: ProbeSettings, program_units: str, kind: str = "z_down") -> str:
    """The single MDI line that runs the cycle, in the interpreter's units."""
    c = cycle_for(kind)
    k = 25.4 if program_units == "G21" else 1.0
    vals = (settings.search_in, settings.fast_in_min, settings.slow_in_min,
            settings.latch_in, settings.retract_in)
    return (f"o<{SUBROUTINE}> call [{c.axis}] [{c.direction}] "
            + " ".join(f"[{v * k:.4f}]" for v in vals))


def tip_diameter(s: MachineSnapshot, cfg: ProbeConfig) -> Optional[float]:
    """The work probe's tip diameter from the tool table (uncalibrated)."""
    for t in s.tools:
        if t.number == cfg.work_probe_tool:
            return t.diameter_in
    return None


def probe_block_reason(s: MachineSnapshot, mode: OperatingMode, cfg: ProbeConfig,
                       settings: ProbeSettings, limits: Optional[tuple] = None,
                       kind: str = "z_down") -> str:
    """'' if a cycle may start, else why not. ``limits``: the INI (min, max)
    for X, Y, Z in machine inches. Mandatory in SIM."""
    for sid in (WORK_PROBE, TOOL_SETTER):
        device = s.probes.get(sid)
        if device is not None and device.present and device.active is None:
            return f"{sid} contact reading unavailable"
    # A selected probe or valid search envelope says nothing about spindle state.
    if s.spindle_dir != 0 or s.spindle_rpm_cmd != 0:
        return "spindle is commanded on or status is invalid: stop it before probing"
    if mode is OperatingMode.SIM:
        for i, axis in enumerate("XYZ"):
            if not limits or len(limits) <= i:
                return f"missing {axis} travel limits in SIM"
            lo, hi = limits[i]
            if not math.isfinite(lo) or not math.isfinite(hi) or lo >= hi:
                return f"invalid {axis} travel limits in SIM"
    if kind == "tool":
        return tool_block_reason(s, mode, cfg, settings, limits)
    if kind == SETTER_CAL:
        return calibrate_block_reason(s, mode, cfg, settings, limits)
    if kind == BORE:
        return bore_block_reason(s, mode, cfg, settings, limits)
    if kind in OUTSIDE_KINDS:
        return outside_block_reason(s, mode, cfg, settings, limits, kind)
    return _work_block_reason(s, mode, cfg, settings, limits, kind)


def _work_block_reason(s, mode, cfg, settings, limits, kind):
    """Shared work-tool checks after the common probe start guards."""
    c = cycle_for(kind)
    if c is None:
        return f"unknown probe cycle {kind!r}"
    if mode is OperatingMode.LIVE:
        return "probing on the machine is not released (PR1-PR5)"
    if not s.connected:
        return "no link"
    if not cfg.work_probe or not s.probes.get(WORK_PROBE) or \
            not s.probes[WORK_PROBE].present:
        return "no work probe (I12) is configured"
    if s.power is not PowerState.ON:
        return "machine is not on"
    if not s.all_homed:
        return "home all axes first"
    if s.program_state is not ProgramState.IDLE:
        return "a program is active"
    if not s.at_rest:
        return "axes are moving"
    if s.tool_change_request is not None:
        return "a tool change is waiting"
    if s.probe_busy:
        return "a probe cycle is running"
    for sid, name in ((WORK_PROBE, "work probe"), (TOOL_SETTER, "tool setter")):
        p = s.probes.get(sid)
        if p is not None and p.active:
            return f"the {name} ({sid}) already reads contact: clear it first"
    if cfg.work_probe_tool is None:
        return "INI [PROBE] WORK_PROBE_TOOL is not set"
    if s.tool != cfg.work_probe_tool:
        return f"load the work probe (T{cfg.work_probe_tool}) in the spindle first"
    if abs(s.offsets.tool_length_in) < 1e-12:
        return "tool length compensation (G43) is off: the probe length is not applied"
    if c.axis != 2:
        d = tip_diameter(s, cfg)
        if not d or d <= 0:
            return (f"T{cfg.work_probe_tool} has no diameter in the tool table: "
                    "the tip radius is needed for an edge")
    why = settings.problem()
    if why:
        return why
    if c.axis != 2 and (not math.isfinite(s.offsets.rotation_deg)
                        or abs(s.offsets.rotation_deg) > 1e-9):
        return "the work system is rotated or invalid: XY probing requires zero rotation"
    if limits is not None:
        if len(limits) <= c.axis:
            return f"missing {c.letter} travel limits"
        lo, hi = limits[c.axis]
        pos = s.axes[c.axis].machine_in
        if not all(map(math.isfinite, (lo, hi, pos))) or lo >= hi:
            return f"invalid {c.letter} position or travel limits"
        # mill_probe can latch past a late trip or retract from an
        # immediate second trip at the backoff point.
        # Bound both four-decimal MDI encodings and the unrounded mock.
        def span(a, b):
            return max(a + b, *( (float(f"{a*k:.4f}") + float(f"{b*k:.4f}")) / k
                                  for k in (1.0, 25.4)))

        for move, distance in (
                ("search and latch", span(settings.search_in, settings.latch_in)),
                ("backoff and retract", -span(settings.latch_in, settings.retract_in))):
            end = pos + c.direction * distance
            if end < lo - 1e-9 or end > hi + 1e-9:
                return (f"{move} would leave {c.letter} travel ({end:.4f} in machine, "
                        f"limits {lo:g} to {hi:g}): move back or reduce travel")
    return ""


def proposed_work_offset(kind: str, trip_machine: float, tool_length_in: float,
                         g92_in: float, value_in: float = 0.0,
                         tip_diameter_in: float = 0.0) -> float:
    """G5x value (machine, in) on the cycle's axis that makes the touched
    feature read ``value_in``.

    Z: work Z = machine Z - G5x Z - G92 Z - tool length, so G5x Z =
    trip - tool length - G92 Z - v. X/Y: the tip centre stops one radius
    short of the edge, so edge = trip + direction * radius and G5x = edge -
    G92 - v (no tool length in X/Y)."""
    c = cycle_for(kind)
    if c.axis == 2:
        return trip_machine - tool_length_in - g92_in - value_in
    edge = trip_machine + c.direction * tip_diameter_in / 2.0
    return edge - g92_in - value_in


def proposed_work_z(trip_machine_z: float, tool_length_in: float, g92_z_in: float,
                    surface_value_in: float = 0.0) -> float:
    return proposed_work_offset("z_down", trip_machine_z, tool_length_in, g92_z_in,
                                surface_value_in)


# ---------------------------------------------------------------- tool setter
TOOL_SUBROUTINE = "mill_probe_tool"


def _common_block(s: MachineSnapshot, mode: OperatingMode) -> str:
    if mode is OperatingMode.LIVE:
        return "probing on the machine is not released (PR1-PR5)"
    if not s.connected:
        return "no link"
    if s.power is not PowerState.ON:
        return "machine is not on"
    if not s.all_homed:
        return "home all axes first"
    if s.program_state is not ProgramState.IDLE:
        return "a program is active"
    if not s.at_rest:
        return "axes are moving"
    if s.tool_change_request is not None:
        return "a tool change is waiting"
    if s.probe_busy:
        return "a probe cycle is running"
    for sid, name in ((WORK_PROBE, "work probe"), (TOOL_SETTER, "tool setter")):
        p = s.probes.get(sid)
        if p is not None and p.active:
            return f"the {name} ({sid}) already reads contact: clear it first"
    return ""


def tool_block_reason(s: MachineSnapshot, mode: OperatingMode, cfg: ProbeConfig,
                      settings: ProbeSettings, limits: Optional[tuple] = None) -> str:
    """'' if the tool in the spindle may be measured on the setter."""
    if not cfg.tool_setter or not s.probes.get(TOOL_SETTER) or \
            not s.probes[TOOL_SETTER].present:
        return "no tool setter (I13) is configured"
    why = _common_block(s, mode)
    if why:
        return why
    if cfg.setter_xy is None or cfg.setter_zero_z is None:
        return "INI [PROBE] SETTER_X, SETTER_Y and SETTER_ZERO_Z are not all set"
    if not s.tool:
        return "no tool in the spindle"
    if s.tool == cfg.work_probe_tool:
        return "the work probe is in the spindle: measure cutters on the setter"
    if not any(t.number == s.tool for t in s.tools):
        return f"T{s.tool} is not in the tool table"
    if s.spindle_dir != 0 or s.spindle_rpm_cmd != 0:
        return "spindle is commanded on: stop it before touching the setter"
    why = settings.problem()
    if why:
        return why
    if limits and len(limits) > 2:
        (x0, x1), (y0, y1), (z0, z1) = limits[:3]
        # mill_probe_tool searches down from the top, then latches
        # below the first trip. Check the mock and both MDI encodings.
        values = (*cfg.setter_xy, setter_top_in(limits), cfg.setter_search_in,
                  settings.latch_in)
        for k in (None, 1.0, 25.4):
            x, y, top, search, latch = (values if k is None else
                tuple(float(f"{v * k:.4f}") / k for v in values))
            if not (x0 <= x <= x1 and y0 <= y <= y1):
                return "the setter position is outside X/Y travel"
            if not z0 < top < z1:
                return "the commanded Z top is not strictly inside Z travel"
            if not math.isfinite(search) or search <= 0:
                return "the setter search must be positive and finite"
            if top - search - latch < z0 - 1e-9:
                return "the setter search and slow pass would leave Z travel"
    return ""


# The setter cycle starts with G53 G0 Z<top>. Commanding exactly the Z soft
# limit is refused by motion ("Exceeded POSITIVE soft limit", found on the mill
# PC, 2026-12-18), so the top sits this far inside it. Larger than the 4-decimal
# rounding of either unit (0.0001 in, 0.0001 mm).
SETTER_TOP_MARGIN_IN = 0.001


def setter_top_in(limits) -> float:
    """Machine Z, inches, that the setter cycle retracts to."""
    z1 = limits[2][1] if limits and len(limits) > 2 else 0.0
    return z1 - SETTER_TOP_MARGIN_IN


def tool_call_line(cfg: ProbeConfig, settings: ProbeSettings, program_units: str,
                   z_top_in: float = 0.0) -> str:
    """One MDI line: to the top of Z, over the setter, search down, measure,
    back to the top. Values in the interpreter's current units."""
    k = 25.4 if program_units == "G21" else 1.0
    vals = (cfg.setter_xy[0], cfg.setter_xy[1], z_top_in, cfg.setter_search_in,
            settings.fast_in_min, settings.slow_in_min, settings.latch_in)
    return f"o<{TOOL_SUBROUTINE}> call " + " ".join(f"[{v * k:.4f}]" for v in vals)


def measured_tool_length(trip_machine_z: float, cfg: ProbeConfig) -> float:
    """Gauge line at trip minus the zero-length trip height."""
    return trip_machine_z - cfg.setter_zero_z


# -- setter calibration (R18, accepted) ----------------------------------------
# The reference tool is measured with the same cycle; the result is only a
# PROPOSED SETTER_ZERO_Z for review. Nothing writes the INI or a parameter.
SETTER_CAL = "setter_cal"
TOOL_KINDS = ("tool", SETTER_CAL)


def calibrate_block_reason(s: MachineSnapshot, mode: OperatingMode, cfg: ProbeConfig,
                           settings: ProbeSettings, limits: Optional[tuple] = None) -> str:
    if cfg.setter_ref_tool is None or cfg.setter_ref_length is None:
        return "INI [PROBE] SETTER_REF_TOOL and SETTER_REF_LENGTH are not set"
    if s.tool != cfg.setter_ref_tool:
        return f"load the reference tool (T{cfg.setter_ref_tool}) to calibrate the setter"
    # The cycle itself does not use SETTER_ZERO_Z, so calibrating works without one.
    zero = cfg.setter_zero_z if cfg.setter_zero_z is not None else 0.0
    return tool_block_reason(s, mode, replace(cfg, setter_zero_z=zero), settings, limits)


def proposed_setter_zero(trip_machine_z: float, cfg: ProbeConfig) -> float:
    """Machine Z at which a zero-length tool would trip: trip - reference length."""
    return trip_machine_z - cfg.setter_ref_length


# ---------------------------------------------------------------- bore centre
BORE = "bore"
BORE_SUBROUTINE = "mill_probe_bore"
BORE_TAG = "mill_probe_bore"


def bore_block_reason(s: MachineSnapshot, mode: OperatingMode, cfg: ProbeConfig,
                      settings: ProbeSettings, limits: Optional[tuple] = None) -> str:
    """Like an edge in each of +X, -X, +Y, -Y from the start point."""
    for kind in ("x_plus", "x_minus", "y_plus", "y_minus"):
        why = probe_block_reason(s, mode, cfg, settings, limits, kind)
        if why:
            return why
    if abs(s.offsets.rotation_deg) > 1e-9:
        return "the work system is rotated (G10 R): bore centring assumes no rotation"
    return ""


def bore_call_line(settings: ProbeSettings, program_units: str) -> str:
    k = 25.4 if program_units == "G21" else 1.0
    vals = (settings.search_in, settings.fast_in_min, settings.slow_in_min, settings.latch_in)
    return f"o<{BORE_SUBROUTINE}> call " + " ".join(f"[{v * k:.4f}]" for v in vals)


def parse_bore_message(text: str, program_units: str) -> Optional[tuple]:
    """The four contacts from the subroutine's DEBUG line, in inches."""
    if BORE_TAG not in text:
        return None
    try:
        vals = [float(v) for v in text.split(BORE_TAG, 1)[1].split()[:4]]
    except ValueError:
        return None
    if len(vals) != 4 or not all(math.isfinite(v) for v in vals):
        return None
    k = 1 / 25.4 if program_units == "G21" else 1.0
    return tuple(v * k for v in vals)


@dataclass(frozen=True)
class BoreFit:
    centre_work: tuple          # (x, y) in the active system when measured
    diameter_x: float
    diameter_y: float

    @property
    def roundness(self) -> float:
        return abs(self.diameter_x - self.diameter_y)


def fit_bore(contacts: tuple, tip_diameter_in: float) -> BoreFit:
    """Centre and diameters from tip-centre contacts (+X, -X, +Y, -Y)."""
    xp, xm, yp, ym = contacts
    return BoreFit(((xp + xm) / 2, (yp + ym) / 2), xp - xm + tip_diameter_in,
                   yp - ym + tip_diameter_in)


# -- probe select (R17, accepted by Codex 2026-12-15) -------------------------
# The GUI exports probe-select; HAL passes only the selected device to
# motion.probe-input and raises probe-fault (which also aborts through halui)
# on a contact from the other device or an invalid selection.
SELECT_NONE, SELECT_WORK, SELECT_TOOL = 0, 1, 2
SELECT_PINS = frozenset({"probe-select", "probe-fault"})


def select_for(kind: str) -> int:
    return SELECT_TOOL if kind in TOOL_KINDS else SELECT_WORK


def selection_fault(select: int, work: bool, tool: bool) -> str:
    """Why an armed cycle must stop, from the raw inputs ('' = fine)."""
    if select == SELECT_WORK and tool:
        return "Tool setter (I13) contact during a work-probe cycle: aborted"
    if select == SELECT_TOOL and work:
        return "Work probe (I12) contact during a tool-setter cycle: aborted"
    if select not in (SELECT_WORK, SELECT_TOOL):
        return f"Probe selection lost or invalid ({select}): aborted"
    return ""


def release_fault(select: int, work: bool, tool: bool) -> str:
    """A finished cycle whose device still reads contact measured nothing."""
    if select == SELECT_WORK and work:
        return "The work probe (I12) did not release after the retract"
    if select == SELECT_TOOL and tool:
        return "The tool setter (I13) did not release after the retract"
    return ""


# -- work probe calibration (PR2, Codex decision 2026-12-15) ------------------
# Tip: a ring gauge of known inside diameter, probed as a bore several times.
# The first pass only centres the tip; the later, centred passes measure. The
# effective tip diameter is the ring ID minus the tip-centre span, per axis.
# Length: a plane at a known Z in the active work system. Measured values are
# kept apart from the proposal; nothing is written until an explicit Apply.
CAL_PASSES = 3
RING_ID_RANGE_IN = (0.25, 4.0)
TIP_REPEAT_LIMIT_IN = 0.0005          # spread of the centred estimates


@dataclass(frozen=True)
class TipCalibration:
    ring_id_in: float
    spans: tuple                  # ((x span, y span), ...) of tip centres, per pass

    @property
    def estimates(self) -> tuple:
        """Effective tip diameters from the centred passes, X and Y of each."""
        return tuple(self.ring_id_in - v for p in self.spans[1:] for v in p)

    @property
    def proposed(self) -> float:
        e = self.estimates
        return sum(e) / len(e)

    @property
    def spread(self) -> float:
        e = self.estimates
        return max(e) - min(e)

    def problem(self) -> str:
        if len(self.spans) < 2:
            return "not enough centred passes"
        if self.proposed <= 0:
            return "the ring measures larger than its ID: check the ring and its size"
        if self.spread > TIP_REPEAT_LIMIT_IN:
            return (f"passes disagree by {self.spread:.5f} in (limit "
                    f"{TIP_REPEAT_LIMIT_IN:.4f}): clean the ring and tip, then repeat")
        return ""


def tip_calibration(ring_id_in: float, contacts_per_pass) -> TipCalibration:
    """``contacts_per_pass``: the bore cycle's (+X, -X, +Y, -Y) tip-centre
    contacts of each pass, in order."""
    return TipCalibration(ring_id_in, tuple((xp - xm, yp - ym)
                                            for xp, xm, yp, ym in contacts_per_pass))


def ring_id_problem(ring_id_in: float) -> str:
    lo, hi = RING_ID_RANGE_IN
    if not lo <= ring_id_in <= hi:
        return f"ring ID must be {lo:g}-{hi:g} in"
    return ""


def probe_length_from_plane(trip_machine_z: float, plane_work_z: float, g5x_z: float,
                            g92_z: float) -> float:
    """Work probe length (gauge line to tip) from a contact on a plane that
    reads ``plane_work_z`` in the active system: the tip was at machine
    plane_work_z + G5x Z + G92 Z when the gauge line was at the trip."""
    return trip_machine_z - (plane_work_z + g5x_z + g92_z)



# -- boss and corner, from outside (Codex clearance rules, 2026-12-15) ----------
# Every traverse happens with the tip at an explicit clearance Z (work, tip),
# every descent to the probing depth is a guarded G38.3 at a planned approach
# point, each side backs away and must read released before lifting, and the
# whole bounded path is checked against travel before any motion. A fault
# stops where it is: no automatic recovery moves.
BOSS, CORNER = "boss", "corner"
OUTSIDE_KINDS = (BOSS, CORNER)
OUTSIDE_SUBROUTINE = {BOSS: "mill_probe_boss", CORNER: "mill_probe_corner"}
MARGIN_RANGE_IN = (0.05, 1.0)
OBSTRUCTION_EPS_IN = 1e-6       # below any displayed digit in either unit
CORNERS = {                       # label: direction toward the part in X, Y
    "front left": (1, 1), "front right": (-1, 1),
    "back left": (1, -1), "back right": (-1, -1),
}


@dataclass(frozen=True)
class Outside:
    size_in: float          # boss: rough diameter or width; corner: inset along each face
    margin_in: float        # boss: clear distance outside the feature at each approach
    probe_z_in: float       # tip Z (active work system) for the side contacts
    clear_z_in: float       # tip Z (active work system) for every traverse
    dirs: tuple = (1, 1)    # corner: direction toward the part in X and Y
    # Codex R17 (176cf91): the highest stock, fixture or clamp top in the
    # traverse region, tip Z in the active work system, entered by the operator
    # for this session only. ``setup_key`` is clearance_key() of the snapshot
    # it was entered against; any later change of tool, compensation or work
    # frame makes the entry stale.
    obstruction_z_in: Optional[float] = None
    setup_key: tuple = ()

    def problem(self, kind: str) -> str:
        vals = (self.size_in, self.margin_in, self.probe_z_in, self.clear_z_in)
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals):
            return "boss/corner geometry is missing"
        if self.size_in <= 0:
            return ("enter the boss's rough size" if kind == BOSS else
                    "enter how far along each face to probe")
        lo, hi = MARGIN_RANGE_IN
        if kind == BOSS and not lo <= self.margin_in <= hi:
            return f"approach margin must be {lo:g} to {hi:g} in"
        if self.clear_z_in <= self.probe_z_in:
            return "clearance Z must be above the probing Z"
        h = self.obstruction_z_in
        if h is None:
            return "enter the highest stock, fixture or clamp top (Z) in the probing area"
        if isinstance(h, bool) or not isinstance(h, (int, float)) or not math.isfinite(h):
            return "the highest obstruction Z is not a number"
        # Strictly above, beyond float noise: -76.2 mm typed is -3.0 in to within
        # 1e-15, and that must count as equal, not as a margin.
        if self.clear_z_in - h <= OBSTRUCTION_EPS_IN:
            return (f"clearance Z ({self.clear_z_in:.4f} in) must be above the highest "
                    f"obstruction ({h:.4f} in)")
        if kind == CORNER and self.dirs not in CORNERS.values():
            return "pick which corner"
        return ""


def clearance_key(s: MachineSnapshot) -> tuple:
    """What an obstruction height entry depends on: the tool in the spindle
    and its table entry, length compensation, and the active work frame.
    Display units are not part of it (the entry is held in inches)."""
    o = s.offsets
    r = lambda v: round(float(v), 6)                      # noqa: E731
    entry = next(((r(t.z_offset_in), r(t.diameter_in)) for t in s.tools
                  if t.number == s.tool), None)
    return (s.tool, entry, r(o.tool_length_in), o.active_index,
            tuple(r(v) for v in o.wcs[o.active_index]), tuple(r(v) for v in o.g92),
            r(o.rotation_deg), tuple(a.homed for a in s.axes))


def confirm_obstruction(o: Outside, s: MachineSnapshot, z_in: Optional[float]) -> Outside:
    """The entry ``z_in`` bound to the setup in ``s``."""
    return replace(o, obstruction_z_in=z_in, setup_key=clearance_key(s))


def outside_search(kind: str, settings: ProbeSettings) -> float:
    o = settings.outside
    return 2 * o.margin_in if kind == BOSS else settings.search_in


def outside_points(kind: str, start_xy: tuple, settings: ProbeSettings,
                   tip_d: float) -> list:
    """Every tip-centre XY (work) the cycle may reach: approach points and the
    far end of each search. Boss Y sides use the X centre, bounded by start
    +/- margin."""
    o = settings.outside
    x0, y0 = start_xy
    if kind == BOSS:
        reach = o.size_in / 2 + tip_d / 2 + o.margin_in
        far = reach - 2 * o.margin_in
        m = o.margin_in
        pts = []
        for sx in (1, -1):
            pts += [(x0 + sx * reach, y0), (x0 + sx * far, y0)]
        for cx in (x0 - m, x0 + m):
            for sy in (1, -1):
                pts += [(cx, y0 + sy * reach), (cx, y0 + sy * far)]
        return pts
    dx, dy = o.dirs
    s = settings.search_in
    return [(x0, y0), (x0, y0 + dy * o.size_in), (x0 + dx * s, y0 + dy * o.size_in),
            (x0 + dx * o.size_in, y0), (x0 + dx * o.size_in, y0 + dy * s)]


def outside_block_reason(s: MachineSnapshot, mode: OperatingMode, cfg: ProbeConfig,
                         settings: ProbeSettings, limits: Optional[tuple],
                         kind: str) -> str:
    # The common probe checks (device, T99, G43, tip size, settings) via one edge.
    plain = replace(settings, outside=None)
    why = _work_block_reason(s, mode, cfg, plain, None, "x_plus")
    if why:
        return why
    o = settings.outside
    if o is None:
        return "boss/corner geometry is missing"
    why = o.problem(kind)
    if why:
        return why
    if o.setup_key != clearance_key(s):
        return ("the tool, compensation or work frame changed since the highest "
                "obstruction was entered: enter it again")
    if s.spindle_dir != 0 or s.spindle_rpm_cmd != 0:
        return "spindle is commanded on: stop it before probing"
    if abs(s.offsets.rotation_deg) > 1e-9:
        return "the work system is rotated (G10 R): boss and corner cycles assume none"
    if kind == BOSS and 2 * o.margin_in <= settings.latch_in:
        return "back-off must be shorter than twice the margin"
    if not limits or len(limits) < 3:
        return "travel limits unknown: the whole path cannot be checked"
    off = [s.axes[i].machine_in - s.axes[i].work_in for i in range(3)]
    tip_d = tip_diameter(s, cfg) or 0.0
    start = (s.axes[0].work_in, s.axes[1].work_in)
    for x, y in outside_points(kind, start, settings, tip_d):
        for axis, v in ((0, x), (1, y)):
            m = v + off[axis]
            lo, hi = limits[axis]
            if m < lo - 1e-9 or m > hi + 1e-9:
                return (f"the path leaves {'XY'[axis]} travel ({m:.4f} in machine, limits "
                        f"{lo:g} to {hi:g}): move the start or shrink the cycle")
    zlo, zhi = limits[2]
    for name, z in (("clearance", o.clear_z_in), ("probing", o.probe_z_in)):
        m = z + off[2]
        if m < zlo - 1e-9 or m > zhi + 1e-9:
            return (f"the {name} Z is outside Z travel ({m:.4f} in machine, limits "
                    f"{zlo:g} to {zhi:g})")
    return ""


def outside_call_line(kind: str, settings: ProbeSettings, program_units: str,
                      tip_d: float) -> str:
    k = 25.4 if program_units == "G21" else 1.0
    o = settings.outside
    lengths = lambda *v: " ".join(f"[{x * k:.4f}]" for x in v)   # noqa: E731
    feeds = (outside_search(kind, settings), settings.fast_in_min, settings.slow_in_min,
             settings.latch_in, o.probe_z_in, o.clear_z_in)
    if kind == BOSS:
        reach = o.size_in / 2 + tip_d / 2 + o.margin_in
        return f"o<{OUTSIDE_SUBROUTINE[BOSS]}> call {lengths(reach, *feeds)}"
    dx, dy = o.dirs
    return (f"o<{OUTSIDE_SUBROUTINE[CORNER]}> call [{dx}] [{dy}] "
            f"{lengths(o.size_in, *feeds)}")


def parse_outside_message(text: str, program_units: str, kind: str) -> Optional[tuple]:
    """Contacts from the boss (4) or corner (2) subroutine's DEBUG line, in inches."""
    tag = OUTSIDE_SUBROUTINE[kind]
    n = 4 if kind == BOSS else 2
    if tag not in text:
        return None
    try:
        vals = [float(v) for v in text.split(tag, 1)[1].split()[:n]]
    except ValueError:
        return None
    if len(vals) != n or not all(math.isfinite(v) for v in vals):
        return None
    k = 1 / 25.4 if program_units == "G21" else 1.0
    return tuple(v * k for v in vals)


def fit_boss(contacts: tuple, tip_diameter_in: float) -> BoreFit:
    """Centre and sizes from tip-centre contacts taken from the +X, -X, +Y and
    -Y sides (moving inward). Outside: size = span - tip diameter."""
    xp, xm, yp, ym = contacts
    return BoreFit(((xp + xm) / 2, (yp + ym) / 2), xp - xm - tip_diameter_in,
                   yp - ym - tip_diameter_in)


def corner_point(contacts: tuple, dirs: tuple, tip_diameter_in: float) -> tuple:
    """Corner (work X, Y): each tip-centre contact plus a radius toward the part."""
    (xc, yc), (dx, dy), r = contacts, dirs, tip_diameter_in / 2
    return xc + dx * r, yc + dy * r
