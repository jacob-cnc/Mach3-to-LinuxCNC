"""LinuxCNC backend for SIM and LIVE modes. PREPARED, NOT QUALIFIED.

This module has never been run against LinuxCNC or hardware. It defines how
the GUI will talk to LinuxCNC so the interface can be reviewed now and tested
in a LinuxCNC simulation profile in P4. Rules it enforces:

* Mode is explicit. SIM refuses to attach unless the running INI declares
  ``[MILL_GUI] PROFILE = sim``; LIVE requires ``PROFILE = live``. A mismatch,
  missing key or failed import leaves the backend disconnected. There is no
  fallback to the mock.
* Connection loss locks every command and reports the loss. Nothing is
  replayed on reconnect; wheel origins are rebased by HAL.
* Panel signals (P00-P06, I10, I11) and status inputs (I09, I12-I17) are read
  through the ``mill-gui`` HAL component. Its pins carry the register signal
  names (I09 -> ``mill-gui.estop-ok``) and are bound by name to HAL signals
  that the reviewed HAL files create. Board pins are bound in those files,
  never here. Pause/resume/step are owned by HAL (lathe pattern); the GUI only
  dispatches the validated idle start and writes two settings
  (``mill-jog-vel-mode``, ``mill-single-block``).
* No widget drives a raw output. M/S/O rows are read for diagnostics only.

Requested interface items are listed in agent-sync/claude-gui.md.
"""

from __future__ import annotations

import os
import time
from dataclasses import replace
from math import isfinite
from typing import Optional

from machine.constants import RAPID_SELECT_CODES
from machine.program_subset import forward_problem, spindle_problem
from machine.cycle import ProgramState
from machine.dry_run_hal import (
    ACTIVE_PIN, DRY_RUN_NAMES, DRY_RUN_PINS, INHIBITED_PIN, LATCH_GRACE_S, REQUEST_PIN,
    dry_run_arm_block_reason,
)
from machine.interface import (
    AxisState, CommandResult, CommandStatus, DryRunState, Freshness, MachineBackend, MachineSnapshot,
    OperatingMode, OverrideChannel, PanelState, PowerState, ProbeInput,
    StatusInput, absent_panel_limit_reason, status_block_reason, link_block_reason, manual_block_reason, mdi_block_reason, override_limits_block_reason, home_block_reason, touch_off_block_reason,
    OffsetTable, ToolEntry, WCS_NAMES, table_edit_block_reason, tool_entry_problem,
    tool_change_confirm_block_reason, HalPin, Diagnostic,
)
from machine.linuxcnc_files import (
    IniFiles, edit_tool_record, parse_tool_table, parse_var_file, read_ini,
    wcs_from_params, write_atomically,
)
from machine.jog import JogMode
from machine.linuxcnc_files import wcs_params
from machine.panel_decode import selector_state
from machine.signals import BY_ID, MANDATORY_STATUS, OPTIONAL_STATUS, ABSENT_SWITCHES, SHARED_HOME_LIMITS

STALE_AFTER_S = 0.5
COMPOUND_SETTLE_S = 0.05      # compound route switch: hold wheel jogging off this long (50 servo periods)
ACK_TIMEOUT_S = 2.0
# After MDI, a program load or a run, wait this long before the backend may
# return the task to MANUAL (the interpreter can still read idle just after
# the command is queued).
MANUAL_RETURN_HOLD_S = 0.5
HAL_COMPONENT = "mill-gui"


def hal_pin_name(signal_id: str) -> str:
    """GUI component pin for a register row: the register signal name,
    e.g. I09 -> estop-ok. The pin is bound to the HAL signal of that name."""
    return BY_ID[signal_id].name


# (pin, type, direction) of the GUI component. Every pin is bound by name to a
# HAL signal created by the reviewed HAL files (config/sim/mill-panel-sim.hal).
GUI_PINS = (
    ("estop-ok", "BIT", "IN"), ("estop-ok-valid", "BIT", "IN"),
    ("vfd-fault", "BIT", "IN"), ("vfd-fault-valid", "BIT", "IN"),
    ("cycle-start", "BIT", "IN"), ("cycle-pause", "BIT", "IN"),
    ("probe-work", "BIT", "IN"), ("probe-tool", "BIT", "IN"),
    ("mpg-x", "S32", "IN"), ("mpg-y", "S32", "IN"), ("mpg-z", "S32", "IN"),
    ("jog-select", "S32", "IN"), ("rapid-select", "S32", "IN"),
    ("feed-override", "FLOAT", "IN"), ("spindle-override", "FLOAT", "IN"),
    ("wheel-data-valid", "BIT", "IN"), ("wheel-data-stable", "BIT", "IN"),
    ("jog-enable", "BIT", "IN"), ("mill-start-request", "S32", "IN"),
    ("mill-jog-vel-mode", "BIT", "OUT"), ("mill-single-block", "BIT", "OUT"),
    # Manual tool change handshake (interface request R14, proposed).
    ("tool-change-request", "BIT", "IN"), ("tool-change-number", "S32", "IN"),
    ("tool-changed", "BIT", "OUT"), ("tool-change-acked", "BIT", "IN"),
    # Probe select (R17): 0 none, 1 work probe I12, 2 tool setter I13.
    ("probe-select", "S32", "OUT"), ("probe-fault", "BIT", "IN"),
)


# E04B survey readings. SIM has no linear scales or Mesa trip signal.
POSITION_NAMES = tuple(f"{axis}-{field}" for axis in "xyz"
                       for field in ("pos-cmd", "pos-fb", "pulse-estimate"))
SCALE_PINS = (
    ("x-scale-counts", "S32", "IN"), ("y-scale-counts", "S32", "IN"),
    ("z-scale-counts", "S32", "IN"), ("mesa-link-trip", "BIT", "IN"),
    *((name, "FLOAT", "IN") for name in POSITION_NAMES),
)


# Compound jog routing (machine/compound.py, config/sim/compound-jog-sim.hal).
# SIM only until Codex reviews the HAL change for the LIVE candidate.
COMPOUND_PINS = (
    *((f"compound-{a}-jog", "S32", "OUT") for a in "xyz"),
    *((f"compound-{a}-gain", "FLOAT", "OUT") for a in "xyz"),
    *((f"compound-{a}-cancel", "FLOAT", "OUT") for a in "xyz"),
    ("compound-jog-inhibit", "BIT", "OUT"),
    # The scale motion applies, so the path is computed with the real value.
    ("jog-scale", "FLOAT", "IN"),
)
COMPOUND_NAMES = frozenset(name for name, _, _ in COMPOUND_PINS)


SPINDLE_MONITORS = (
    ("spindle-on", "BIT", "IN"), ("spindle-run-enable", "BIT", "IN"),
    ("spindle-speed", "FLOAT", "IN"), ("spindle-forward", "BIT", "IN"),
    ("spindle-reverse", "BIT", "IN"),
)
SPINDLE_NAMES = frozenset(name for name, _, _ in SPINDLE_MONITORS)


TOOL_CHANGE_PINS = frozenset({"tool-change-request", "tool-change-number", "tool-changed",
                              "tool-change-acked"})


def ini_profile(ini_path: str) -> Optional[str]:
    return read_ini(ini_path).profile


from machine.probing import BORE_TAG, OUTSIDE_SUBROUTINE  # noqa: E402

DATA_TAGS = (BORE_TAG, *OUTSIDE_SUBROUTINE.values())   # cycle results, not for people

PROBE_START_TIMEOUT_S = 3.0
PROBE_MESSAGE_GRACE_S = 0.5


class LiveBackend(MachineBackend):
    def __init__(self, mode: OperatingMode, linuxcnc_module=None, hal_module=None,
                 clock=time.monotonic) -> None:
        if mode is OperatingMode.OFFLINE:
            raise ValueError("LiveBackend serves SIM or LIVE only")
        super().__init__(mode)
        self._gui_pins = GUI_PINS + DRY_RUN_PINS + (
            SCALE_PINS + SPINDLE_MONITORS if mode is OperatingMode.LIVE else COMPOUND_PINS)
        self._dry_run_requested_at: Optional[float] = None
        self._compound_release = False
        self._compound_switch_t = 0.0
        self._panel_absent = False
        self._clock = clock
        self._lc = linuxcnc_module
        self._hal = hal_module
        self._stat = self._cmd = self._err = None
        self._comp = None
        self._connected = False
        self._last_ok = -1e9
        self._seq = 0
        self._start_request = 0
        self._start_counter = None
        self._eligible_start = None
        self._jog_mode = JogMode.INCREMENTAL
        self._pending_jog_mode: Optional[JogMode] = None
        self._bound: set = set()
        self._connect_error = ""
        self._manual_hold_until = -1e9
        self._ini = IniFiles()
        self._probe_cfg = None              # machine.probing.ProbeConfig from the INI
        self._probe_run: Optional[dict] = None
        self._probe_result = None
        self._file_cache: dict = {}         # path -> (file signature, parsed)
        self._snap = MachineSnapshot(mode=mode, fault_reason="not connected")
        self._connect()

    # -- connection ----------------------------------------------------------
    def _connect(self) -> None:
        try:
            if self._lc is None:
                import linuxcnc  # noqa: PLC0415 - only on the LinuxCNC PC
                self._lc = linuxcnc
            stat = self._lc.stat()
            stat.poll()
            profile = ini_profile(getattr(stat, "ini_filename", "") or "")
            if profile != self.mode.value:
                self._connect_error = (f"INI profile is {profile!r}, expected "
                                       f"{self.mode.value!r}: refusing to attach")
                return
            self._ini = read_ini(getattr(stat, "ini_filename", "") or "")
            from machine.probing import read_probe_config  # noqa: PLC0415
            self._probe_cfg = read_probe_config(getattr(stat, "ini_filename", "") or "")
            self._stat, self._cmd = stat, self._lc.command()
            self._err = self._lc.error_channel()
            self._panel_absent = self.mode is OperatingMode.LIVE and self._ini.panel_absent
            if self._panel_absent:
                # The shared HAL creates empty wheel nets even without drivers.
                self._gui_pins = tuple(p for p in self._gui_pins if not p[0].startswith("mpg-"))
            self._comp = self._make_component()
            if self._comp is not None and COMPOUND_NAMES <= self._bound:
                # Start from wheel-only routing, absorbed with jogging held off.
                self._comp["compound-jog-inhibit"] = True
                for axis in "xyz":
                    self._comp[f"compound-{axis}-jog"] = 0
                    self._comp[f"compound-{axis}-gain"] = 0.0
                    self._comp[f"compound-{axis}-cancel"] = 0.0
                self._compound_release = True
                self._compound_switch_t = self._clock()
            self._connected = True
            self._last_ok = self._clock()
        except ImportError:
            self._connect_error = "linuxcnc module not available"
        except Exception as e:  # noqa: BLE001 - any failure leaves us disconnected
            self._connect_error = f"cannot attach to LinuxCNC: {e}"

    def _make_component(self):
        if self._hal is None:
            try:
                import hal  # noqa: PLC0415
                self._hal = hal
            except ImportError:
                return None
        h = self._hal
        comp = h.component(HAL_COMPONENT)
        for name, typ, direction in self._gui_pins:
            comp.newpin(name, getattr(h, f"HAL_{typ}"), getattr(h, f"HAL_{direction}"))
        comp.ready()
        try:
            signals = {sig["NAME"] for sig in h.get_info_signals()}
        except Exception:  # noqa: BLE001
            signals = set()
        self._bound = set()
        for name, _typ, _dir in self._gui_pins:
            # LinuxCNC v2.9.6 src/hal/halmodule.cc returns bool(hal_link != 0).
            # Signal existence alone does not establish a successful link.
            if name in signals and h.connect(f"{HAL_COMPONENT}.{name}", name) is False:
                self._bound.add(name)
        return comp

    def controller_files(self) -> Optional[IniFiles]:
        return self._ini if self._connected and self._ini.ini_path else None

    def close(self) -> None:
        """Remove the mill-gui HAL component and lock commands.

        LinuxCNC's shutdown signals every process that still owns a HAL
        component, so a well-behaved exit removes it first.
        """
        self._connected = False
        self._connect_error = "closed"
        self._disarm_probe()
        comp, self._comp = self._comp, None
        if comp is not None and REQUEST_PIN in self._bound:
            # Drop the request before the pin goes: a removed pin leaves its
            # signal at the last value, so exit must not rely on removal.
            try:
                comp[REQUEST_PIN] = False
            except Exception:  # noqa: BLE001 - closing must never raise
                pass
        if comp is not None and COMPOUND_NAMES <= self._bound:
            try:
                routed = any(comp[f"compound-{axis}-gain"] for axis in "xyz")
                if routed or comp["compound-jog-inhibit"]:
                    # Hand the axes back to their wheels with jogging held off,
                    # let motion absorb the count step (COMPOUND_SETTLE_S),
                    # then release: with no GUI the wheels are direct again.
                    comp["compound-jog-inhibit"] = True
                    for axis in "xyz":
                        comp[f"compound-{axis}-gain"] = 0.0
                        comp[f"compound-{axis}-cancel"] = 0.0
                    time.sleep(COMPOUND_SETTLE_S)
                comp["compound-jog-inhibit"] = False
            except Exception:  # noqa: BLE001 - closing must never raise
                pass
        self._bound = set()
        if comp is not None:
            try:
                comp.exit()
            except Exception:  # noqa: BLE001 - closing must never raise
                pass

    @property
    def connect_error(self) -> str:
        return self._connect_error

    # -- polling -------------------------------------------------------------
    @property
    def snapshot(self) -> MachineSnapshot:
        if not self._connected and self._snap.connected:
            self._snap = replace(self._snap, connected=False, freshness=Freshness.MISSING,
                                 messages=(), fault_reason=self._connect_error or "not connected")
        if (self._snap.connected and self._snap.freshness is Freshness.FRESH
                and self._clock() - self._last_ok > STALE_AFTER_S):
            self._snap = replace(self._snap, freshness=Freshness.STALE)
        return self._snap

    def _run(self, command, args, block, action, *, spindle_stop=False):
        # Any intervening command invalidates a pending press. run_program
        # has already taken its one-use copy before calling this method.
        self._eligible_start = None
        # A GUI timer can be delayed after painting a valid snapshot. Check
        # elapsed time again even if nobody has requested a snapshot since.
        if not self._connected:
            block = "not connected"
        elif (command not in ("abort", "machine_off", "estop") and not spindle_stop
              and not (command == "set_compound_route" and args == "")):
            # The compound handback (route ()) is like abort: local HAL writes
            # that return the wheels to their axes, so stale data never blocks it.
            block = link_block_reason(self.snapshot) or block
        return super()._run(command, args, block, action)

    def poll(self) -> MachineSnapshot:
        now = self._clock()
        # Preserve the last pose on link loss, but never replay drained events.
        if not self._connected:
            self._snap = replace(self._snap, connected=False, freshness=Freshness.MISSING,
                                 messages=(), fault_reason=self._connect_error or "not connected")
            return self._snap
        try:
            self._stat.poll()
            if self._clock() - now > STALE_AFTER_S:
                # Retain the prior pose. No new HAL handshake or automatic
                # mode change based on a delayed status read.
                self._snap = replace(self._snap, connected=True, freshness=Freshness.STALE,
                                     messages=())
                return self._snap
            previous = self.snapshot
            if self._probe_run is not None and previous.freshness is Freshness.STALE:
                # Keep tracking until idle, but the missed interval cannot be recovered.
                self._probe_run["monitoring_gap"] = True
            previous_count = self._start_counter
            self._last_ok = now
            self._seq += 1
            self._snap = self._build(now)
            self._observe_start(previous, previous_count)
            if self.snapshot.freshness is Freshness.FRESH:
                self._return_to_manual_if_idle(now)
        except Exception as e:  # noqa: BLE001
            return self.poll_failed(f"connection lost: {e}")
        return self.snapshot

    def poll_failed(self, reason: str) -> MachineSnapshot:
        self._connected = False
        self._connect_error = reason
        self._eligible_start = None
        self._disarm_probe()
        if self._probe_run is not None:
            from machine.interface import ProbeResult  # noqa: PLC0415
            self._probe_result = ProbeResult(self._probe_run["id"], False, (),
                                             "Probe monitoring lost. Motion state unknown.")
            self._probe_run = None
            self._snap = replace(self._snap, probe_busy=False, probe_result=self._probe_result)
        self._snap = replace(self._snap, connected=False, freshness=Freshness.MISSING,
                             panel=replace(self._snap.panel, connected=False),
                             messages=(), fault_reason=reason)
        return self._snap

    def _get(self, name: str, default=None):
        """Value of a bound GUI pin; ``default`` when unbound (never permissive)."""
        if self._comp is None or name not in getattr(self, "_bound", ()):
            return default
        try:
            return self._comp[name]
        except Exception:  # noqa: BLE001
            return default

    def _status_input(self, sid: str) -> StatusInput:
        name = hal_pin_name(sid)
        raw = self._get(name)
        if raw is None:
            return StatusInput(False, False, None)
        valid = bool(self._get(name + "-valid", False))
        healthy = (not raw) if sid in ("I14", "I16") else bool(raw)   # fault inputs
        return StatusInput(True, valid, healthy if valid else None)

    @staticmethod
    def _file_signature(path):
        info = os.stat(path)
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

    def _cached(self, path: str, parse):
        """Reuse stable samples. File replacement can preserve mtime and size."""
        if not path:
            return None
        try:
            signature = self._file_signature(path)
            hit = self._file_cache.get(path)
            if hit and hit[0] == signature:
                return hit[1]
            self._file_cache.pop(path, None)
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
            parsed = parse(text)
            if self._file_signature(path) != signature:
                return None
        except OSError:
            self._file_cache.pop(path, None)
            return None
        self._file_cache[path] = (signature, parsed)
        return parsed

    def _tools(self, st) -> tuple:
        return self._tool_readback(st)[0]

    def _tool_readback(self, st) -> tuple:
        lines = self._cached(self._ini.tool_table, parse_tool_table)
        out = {}
        for t in getattr(st, "tool_table", ()) or ():
            # Entry 0 is the spindle: with a non-random changer it repeats the
            # loaded tool's own entry. One entry per tool number, or a rewrite
            # would duplicate the loaded tool's line (found by Codex 9066dfb's
            # duplicate-record guard in SIM).
            if t.id <= 0 or t.id in out:
                continue
            prev = lines.get(t.id) if lines is not None else None
            out[t.id] = ToolEntry(t.id, t.zoffset, t.diameter, prev.comment if prev else "")
        warning = ""
        if lines is None:
            warning = "Tool file unavailable. Dimensions come from the controller."
        else:
            for n in sorted(lines.keys() | out.keys()):
                disk, current = lines.get(n), out.get(n)
                if (disk is None or current is None or
                        (disk.z_in, disk.diameter_in) != (current.z_offset_in, current.diameter_in)):
                    warning = (f"T{n} differs between controller and file. "
                               "Dimensions come from the controller and comments from the file. "
                               "Reconcile before editing.")
                    break
        return tuple(sorted(out.values(), key=lambda e: e.number)), warning

    def _offsets(self, st) -> OffsetTable:
        params = self._cached(self._ini.parameter_file, parse_var_file)
        rows = list(wcs_from_params(params) if params else
                    tuple((0.0, 0.0, 0.0) for _ in WCS_NAMES))
        live = [False] * len(WCS_NAMES)
        idx = max(0, min(len(WCS_NAMES) - 1, int(getattr(st, "g5x_index", 1)) - 1))
        rows[idx] = tuple(st.g5x_offset[:3])
        live[idx] = True
        available = tuple(
            all(isfinite(v) for v in row) and
            (live[i] or all(p in (params or {}) for p in wcs_params(i)))
            for i, row in enumerate(rows))
        note = ("Active system from controller. Other rows require complete XYZ file values."
                if params else "Active system only: parameter file not readable")
        return OffsetTable(wcs=tuple(rows), wcs_live=tuple(live), active_index=idx,
                           wcs_available=available,
                           g92=tuple(st.g92_offset[:3]), tool_length_in=st.tool_offset[2],
                           rotation_deg=float(getattr(st, "rotation_xy", 0.0)),
                           source_note=note)

    def _hal_pins(self) -> tuple:
        if self._comp is None:
            return ()
        out = []
        for name, typ, direction in self._gui_pins:
            try:
                value = self._comp[name]
            except Exception:  # noqa: BLE001
                value = None
            if name in POSITION_NAMES and (type(value) not in (float, int) or not isfinite(value)):
                value = None
            out.append(HalPin(name, typ, direction, name in self._bound, value))
        # Retained wheel counts are not fresh observations during a link
        # outage or while HAL is establishing a new count baseline.
        flags = {p.name: p.value for p in out if p.bound and p.name.startswith("wheel-data-")}
        if not (flags.get("wheel-data-valid") == 1 and flags.get("wheel-data-stable") == 1):
            out = [HalPin(p.name, p.type, p.direction, p.bound, None)
                   if p.name.startswith("mpg-") else p for p in out]
        trip = next((p.value for p in out if p.name == "mesa-link-trip" and p.bound), None)
        if self.mode is OperatingMode.LIVE and trip != 0:
            # A latched board loss can leave old raw counts in otherwise fresh polls.
            out = [HalPin(p.name, p.type, p.direction, p.bound, None)
                   if (p.name.endswith("-scale-counts") or p.name in SPINDLE_NAMES
                       or p.name in POSITION_NAMES)
                   else p for p in out]
        return tuple(out)

    def _tool_change_handshake(self) -> Optional[int]:
        """Requested tool while iocontrol waits, else None.

        iocontrol raises tool-change and waits for tool-changed. The GUI's
        confirm raises its tool-changed output; HAL latches that rising edge
        as tool-change-acked (the only thing iocontrol sees) and clears it
        when the request drops. The GUI releases its output as soon as the
        latch has it, so the output is never left high for a later request.
        Without all pins bound no change can complete, the safe side.
        """
        if not TOOL_CHANGE_PINS <= self._bound:
            return None
        requested = bool(self._get("tool-change-request", False))
        acked = bool(self._get("tool-change-acked", False))
        if self._comp["tool-changed"] and (acked or not requested):
            self._comp["tool-changed"] = False
        if requested and not acked and not self._comp["tool-changed"]:
            return int(self._get("tool-change-number", 0))
        return None

    def _auto_busy(self) -> bool:
        """AUTO may still have motion queued after interpreter read-ahead."""
        st, lc = self._stat, self._lc
        return st.task_mode == lc.MODE_AUTO and (
            st.interp_state != lc.INTERP_IDLE
            or getattr(st, "queue", None) != 0
            or getattr(st, "inpos", None) != 1)

    def _build(self, now: float) -> MachineSnapshot:
        lc, st = self._lc, self._stat
        if st.task_state == lc.STATE_ESTOP:
            power = PowerState.ESTOP
        elif st.task_state == lc.STATE_ON:
            power = PowerState.ON
        else:
            power = PowerState.OFF
        if power is not PowerState.ON:
            pstate = ProgramState.NOT_READY
        elif st.interp_state == lc.INTERP_PAUSED or st.paused:
            pstate = ProgramState.PAUSED
        elif self._auto_busy():
            pstate = ProgramState.RUNNING
        else:
            pstate = ProgramState.IDLE
        g5x = tuple(st.g5x_offset[:3])
        g92 = tuple(st.g92_offset[:3])
        tlo = tuple(st.tool_offset[:3])
        axes = []
        for i in range(3):
            m = st.actual_position[i]
            joint = st.joint[i] if hasattr(st, "joint") else {}
            error = joint.get("ferror_current")
            peak = joint.get("ferror_highmark")
            inches = self._ini.linear_units in ("inch", "in")
            vel = joint.get("velocity")
            scale = 1.0 if inches else (1 / 25.4 if self._ini.linear_units in ("mm", "metric") else None)
            velocity_in_s = (vel * scale if scale is not None and type(vel) in (float, int)
                             and isfinite(vel) else 0.0)
            axes.append(AxisState(
                machine_in=m, work_in=m - g5x[i] - g92[i] - tlo[i],
                following_error_in=(error if inches and type(error) in (float, int)
                                    and isfinite(error) else None),
                following_peak_in=(peak if inches and type(peak) in (float, int)
                                   and isfinite(peak) and peak >= 0 else None),
                homed=bool(st.homed[i]),
                velocity_in_s=velocity_in_s,
                moving=abs(st.joint[i]["velocity"]) > 1e-9 if hasattr(st, "joint") else False,
                on_limit=(bool(st.joint[i]["min_hard_limit"] or st.joint[i]["max_hard_limit"])
                          if hasattr(st, "joint") else None),
            ))
        statuses = {sid: self._status_input(sid) for sid in MANDATORY_STATUS + OPTIONAL_STATUS}
        self._start_counter = self._get("mill-start-request")
        if self._start_counter is not None:
            self._start_request = int(self._start_counter)
        at_rest = not any(a.moving for a in axes)
        self._apply_pending_jog_mode(at_rest)
        if (self._compound_release and self._comp is not None
                and self._clock() - self._compound_switch_t >= COMPOUND_SETTLE_S):
            # Held off for >= 50 servo periods by the clock, not by poll count:
            # back-to-back polls can come well inside one servo period, and a
            # release before axis.c has absorbed the count jump becomes motion.
            self._comp["compound-jog-inhibit"] = False
            self._compound_release = False
        single = bool(self._get("mill-single-block", False))
        if single and pstate is ProgramState.PAUSED:
            pstate = ProgramState.STEP_WAIT
        offsets = self._offsets(st)
        tools, tool_warning = self._tool_readback(st)
        tc_request = self._tool_change_handshake()
        units = "G21" if "G21" in " ".join(f"G{g/10:g}" for g in st.gcodes if g > 0) else "G20"
        msgs = []
        while self._err is not None:
            e = self._err.poll()
            if not e:
                break
            msgs.append(str(e[1]))
            # Preserve severity across polls. DEBUG contacts and controller
            # errors share this channel and may arrive in either order.
            if self._probe_run is not None and e[0] in (
                    self._lc.NML_ERROR, self._lc.OPERATOR_ERROR):
                self._probe_run.setdefault("controller_error", msgs[-1])
        dry_run = self._dry_run_state(now)
        pins = self._hal_pins()
        panel = self._panel(st, pins)
        diagnostics = {sid: Diagnostic(measured="not fitted") for sid in ABSENT_SWITCHES}
        # Controller limit flags, not raw electrical levels. Never infer a
        # positive trip from the combined on_limit flag or a missing Mesa link.
        if self.mode is OperatingMode.SIM or any(
                p.name == "mesa-link-trip" and p.bound and p.value == 0 for p in pins):
            for sid, joint in zip(SHARED_HOME_LIMITS, getattr(st, "joint", ())):
                flag = joint.get("max_hard_limit")
                if flag in (0, 1):
                    diagnostics[sid] = Diagnostic(measured="home switch tripped" if flag else "home switch clear")
        if self.mode is OperatingMode.LIVE:
            # O00 is a software command after gating, never proof of rotation.
            signals = {p.name: p.value for p in pins if p.bound}
            # S01 is the magnitude sent to PWM. S02 reports the controller
            # request only. Neither implies that a physical DIR output changed.
            rpm = signals.get("spindle-speed")
            if type(rpm) in (int, float) and isfinite(rpm) and rpm >= 0:
                diagnostics["S01"] = Diagnostic(rpm, None, "rpm cmd")
            forward = signals.get("spindle-forward")
            reverse = signals.get("spindle-reverse")
            if forward in (0, 1) and reverse in (0, 1):
                direction = {(0, 0): "no request", (0, 1): "REV request",
                             (1, 0): "FWD request", (1, 1): "conflicting requests"}[forward, reverse]
                diagnostics["S02"] = Diagnostic(direction)
            enable = signals.get("spindle-run-enable")
            if enable is not None:
                blocked = bool(signals.get("spindle-on")) and not enable
                diagnostics["O00"] = Diagnostic(bool(enable), None, "(inhibited)" if blocked else "")
        return MachineSnapshot(
            diagnostics=diagnostics,
            mode=self.mode, sequence=self._seq, timestamp=now, connected=True,
            freshness=Freshness.FRESH, power=power, program_state=pstate,
            axes=tuple(axes), work_offset_in=tuple(a + b for a, b in zip(g5x, g92)),
            program_units=units, program_file=st.file, program_line=st.motion_line,
            current_feed_in_min=st.current_vel * 60.0,
            spindle_rpm_cmd=st.spindle[0]["speed"] if st.spindle else 0.0,
            spindle_dir=int(st.spindle[0].get("direction", 0)) if st.spindle else 0,
            tool_change_request=tc_request,
            flood_requested=bool(getattr(st, "flood", 0)),
            mist_requested=bool(getattr(st, "mist", 0)),
            tool=st.tool_in_spindle, statuses=statuses,
            limits_overridden=(any(bool(st.joint[i]["override_limits"]) for i in range(3))
                               if hasattr(st, "joint") else False),
            single_block=single,
            panel=panel,
            probes=self._probe_inputs(pins),
            probe_busy=self._probe_track(now, msgs, pins),
            probe_select=int(self._get("probe-select", 0) or 0),
            probe_result=self._probe_result,
            pending_start_request=self._start_request,
            messages=tuple(m for m in msgs if not any(t in m for t in DATA_TAGS)),
            tools=tools, tool_source_warning=tool_warning, offsets=offsets,
            hal_pins=pins, active_wcs=WCS_NAMES[offsets.active_index],
            dry_run=dry_run,
        )

    def _dry_run_state(self, now: float) -> DryRunState:
        """Read the HAL latch back (machine/dry_run_hal.py). A request HAL has
        not latched within LATCH_GRACE_S, or one HAL has dropped (E-stop,
        machine off), is released so the GUI output always matches HAL and the
        next arm is a fresh edge. Never sets the request."""
        if not DRY_RUN_NAMES <= self._bound:
            return DryRunState()
        active = bool(self._get(ACTIVE_PIN, False))
        inhibited = bool(self._get(INHIBITED_PIN, False))
        if active:
            self._dry_run_requested_at = None     # latched: a later drop releases at once
        elif self._comp[REQUEST_PIN]:
            since = self._dry_run_requested_at
            if since is None or now - since > LATCH_GRACE_S:
                self._comp[REQUEST_PIN] = False
                self._dry_run_requested_at = None
        return DryRunState(available=True, active=active, spindle_inhibited=active and inhibited)

    def _panel(self, st, pins) -> PanelState:
        # Decode the exact samples reported in diagnostics. A second read
        # could observe another count or hide a transient read failure.
        values = {p.name: p.value for p in pins if p.bound and p.value is not None}
        code = values.get("jog-select")
        knob = code if code in (1, 2, 3, 4) else None
        rcode = values.get("rapid-select")
        feed_req = values.get("feed-override")
        sp_req = values.get("spindle-override")
        # The requested panel setting is not evidence of the applied scale.
        def readback(value):
            return value if type(value) in (int, float) and isfinite(value) and value >= 0 else None

        spindle_ovr = readback(st.spindle[0].get("override")) if st.spindle else None
        feed_ovr = readback(getattr(st, "feedrate", None))
        rapid_ovr = readback(getattr(st, "rapidrate", None))
        jog_reason = "" if values.get("jog-enable") else "HAL jog-enable off"
        if not self._panel_absent:
            if values.get("wheel-data-valid") != 1:
                jog_reason = "wheel data unavailable"
            elif values.get("wheel-data-stable") != 1:
                jog_reason = "wheel recovery unconfirmed"
        return PanelState(
            wheel_counts=tuple(int(values.get(n, 0)) for n in ("mpg-x", "mpg-y", "mpg-z")),
            knob_detent=None if self._panel_absent else knob,
            knob_state="absent" if self._panel_absent else selector_state(code),
            jog_mode=self._jog_mode, pending_jog_mode=self._pending_jog_mode,
            jog_block_reason=jog_reason,
            feed=OverrideChannel(feed_req, feed_ovr, feed_req is not None),
            spindle=OverrideChannel(sp_req, spindle_ovr, sp_req is not None),
            rapid=OverrideChannel(RAPID_SELECT_CODES.get(rcode), rapid_ovr,
                                  rcode in RAPID_SELECT_CODES),
            rapid_code=rcode,
            rapid_state="ok" if rcode in RAPID_SELECT_CODES else selector_state(rcode),
            start_pressed=bool(values.get("cycle-start", False)),
            pause_pressed=bool(values.get("cycle-pause", False)),
            # Sample availability only. Cabinet buttons and the jog gate can
            # remain readable without any panel data. Preserve partial reads.
            connected=not self._panel_absent and any(name in values for name in (
                "mpg-x", "mpg-y", "mpg-z", "jog-select", "rapid-select",
                "feed-override", "spindle-override")),
        )

    def _apply_pending_jog_mode(self, at_rest: bool) -> None:
        if self._pending_jog_mode is not None and at_rest and self._comp is not None:
            self._jog_mode = self._pending_jog_mode
            self._pending_jog_mode = None
            self._comp["mill-jog-vel-mode"] = self._jog_mode is JogMode.VELOCITY

    # -- commands --------------------------------------------------------------
    def _return_to_manual_if_idle(self, now: float) -> None:
        """Put the task back in MANUAL once MDI or a program has finished.

        The panel wheels are enabled only in manual mode (sim HAL jog-enable
        chain, halui.mode.is-manual), so leaving the task in MDI or AUTO after
        a command would silently disable them. Paused or running programs are
        never touched.
        """
        lc, st = self._lc, self._stat
        if (now < self._manual_hold_until
                or st.task_state != lc.STATE_ON
                or st.task_mode == lc.MODE_MANUAL
                or self._auto_busy()
                or st.interp_state != lc.INTERP_IDLE
                or st.paused
                or getattr(st, "state", None) == getattr(lc, "RCS_EXEC", object())):
            return
        self._cmd.mode(lc.MODE_MANUAL)
        self._manual_hold_until = now + MANUAL_RETURN_HOLD_S

    def _hold_mode(self) -> None:
        self._manual_hold_until = self._clock() + MANUAL_RETURN_HOLD_S

    def _wait(self) -> None:
        if self._cmd.wait_complete(ACK_TIMEOUT_S) == -1:
            raise TimeoutError("LinuxCNC did not acknowledge")

    def _mode(self, m) -> None:
        self._cmd.mode(m)
        self._wait()

    def estop(self) -> CommandResult:
        def act():
            self._cmd.state(self._lc.STATE_ESTOP)
        # Software E-stop is attempted whenever a link exists.
        return self._run("estop", "", "" if self._connected else "not connected", act)

    def estop_reset(self) -> CommandResult:
        def act():
            i09 = self._snap.statuses.get("I09")
            if i09 is None or not i09.permits:
                # Same rule as the mock: no reset while the E-stop chain is not
                # reported healthy (LinuxCNC would refuse it too, silently).
                return f"I09 {i09.describe() if i09 else 'missing'}"
            self._cmd.state(self._lc.STATE_ESTOP_RESET)
            self._wait()
        return self._run("estop_reset", "", link_block_reason(self._snap), act)

    def machine_on(self) -> CommandResult:
        def act():
            # A board fault can arrive after the last displayed snapshot.
            # Require both the displayed and current mandatory inputs.
            for sid in MANDATORY_STATUS:
                current = self._status_input(sid)
                if not current.permits:
                    return f"{sid} {current.describe()}"
            self._cmd.state(self._lc.STATE_ON)
            self._wait()
        block = (link_block_reason(self._snap) or status_block_reason(self._snap)
                 or absent_panel_limit_reason(self._snap))
        return self._run("machine_on", "", block, act)

    def machine_off(self) -> CommandResult:
        def act():
            self._cmd.state(self._lc.STATE_OFF)
        return self._run("machine_off", "", "" if self._connected else "not connected", act)

    def home_all(self) -> CommandResult:
        def act():
            self._mode(self._lc.MODE_MANUAL)
            self._cmd.teleop_enable(0)
            self._cmd.home(-1)
        return self._run("home_all", "", home_block_reason(self._snap), act)

    def override_limits(self) -> CommandResult:
        def act():
            self._mode(self._lc.MODE_MANUAL)
            self._cmd.override_limits()
        return self._run("override_limits", "", override_limits_block_reason(self._snap), act)

    def compound_unavailable_reason(self) -> str:
        if self.mode is not OperatingMode.SIM:
            return "compound jog is SIM only until the HAL routing is reviewed for LIVE"
        if self._panel_absent:
            return "no handwheel panel fitted"
        if self._comp is None or not COMPOUND_NAMES <= getattr(self, "_bound", set()):
            return "compound jog HAL routing not found in this configuration"
        return ""

    def set_compound_route(self, axes: tuple) -> CommandResult:
        def act():
            if any(a not in (0, 1, 2) for a in axes) or len(set(axes)) != len(axes):
                return "invalid compound axes"
            if why := self.compound_unavailable_reason():
                return why
            comp = self._comp
            comp["compound-jog-inhibit"] = True       # hold wheel jogging off first
            for i, axis in enumerate("xyz"):
                comp[f"compound-{axis}-jog"] = 0
                comp[f"compound-{axis}-gain"] = 1.0 if i in axes else 0.0
                comp[f"compound-{axis}-cancel"] = -1.0 if i in axes else 0.0
            self._compound_release = True             # released after COMPOUND_SETTLE_S
            self._compound_switch_t = self._clock()
            return None
        block = (link_block_reason(self._snap) or manual_block_reason(self._snap)) if axes else None
        return self._run("set_compound_route", ",".join(map(str, axes)), block, act)

    def compound_settling(self) -> bool:
        return self._compound_release

    def jog_scale_in(self):
        v = self._get("jog-scale")
        return float(v) if isinstance(v, (int, float)) and isfinite(v) and v > 0 else None

    def set_compound_counts(self, totals: tuple) -> None:
        if self._comp is None or not COMPOUND_NAMES <= getattr(self, "_bound", set()):
            return
        for axis, value in zip("xyz", totals):
            self._comp[f"compound-{axis}-jog"] = int(value)

    def set_jog_mode(self, mode: JogMode) -> CommandResult:
        def act():
            if "mill-jog-vel-mode" not in getattr(self, "_bound", ()):
                return "HAL signal mill-jog-vel-mode not available"
            self._pending_jog_mode = None if mode is self._jog_mode else mode
            self._apply_pending_jog_mode(self._snap.at_rest)
        return self._run("set_jog_mode", mode.value, link_block_reason(self._snap), act)

    def mdi(self, command: str) -> CommandResult:
        def act():
            why = forward_problem(command)
            if why:
                return why
            self._mode(self._lc.MODE_MDI)
            self._hold_mode()
            self._cmd.mdi(command)
        return self._run("mdi", command, mdi_block_reason(self._snap), act)

    def touch_off(self, axis: int, value_in: float) -> CommandResult:
        # G10 L20 interprets the value in the interpreter's active units.
        val = value_in * 25.4 if self._snap.program_units == "G21" else value_in
        return self._mdi_as("touch_off", f"G10 L20 P0 {'XYZ'[axis]}{val:.6f}",
                            touch_off_block_reason(self._snap))

    def spindle(self, direction: int, rpm: float) -> CommandResult:
        def act():
            why = spindle_problem(direction, rpm)
            if why:
                return why
            if direction == 0:
                self._cmd.spindle(self._lc.SPINDLE_OFF)
            else:
                self._cmd.spindle(self._lc.SPINDLE_FORWARD, rpm)
        block = manual_block_reason(self._snap) if direction else ""
        return self._run("spindle", f"dir={direction} rpm={rpm:g}", block, act,
                         spindle_stop=direction == 0)

    def load_program(self, path: str) -> CommandResult:
        def replacement_block():
            # Sample status without the GUI poll's mode changes or event drain.
            # AUTO acknowledgement can take long enough for a cycle to start.
            st = self._stat
            try:
                st.poll()
            except Exception as exc:
                self.poll_failed(f"connection lost: {exc}")
                return "not connected"
            if self.snapshot.freshness is not Freshness.FRESH:
                return "stale status"
            if (st.interp_state != self._lc.INTERP_IDLE or st.paused
                    or getattr(st, "queue", None) != 0
                    or getattr(st, "inpos", None) != 1):
                return "program active"
            return ""

        def act():
            if self._snap.program_state in (
                    ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT):
                return "program active"
            reason = replacement_block()
            if reason:
                return reason
            self._mode(self._lc.MODE_AUTO)
            self._hold_mode()
            reason = replacement_block()
            if reason:
                return reason
            if self._stat.task_mode != self._lc.MODE_AUTO:
                return "AUTO mode not confirmed"
            self._cmd.program_open(path)
        return self._run("load_program", path, link_block_reason(self._snap), act)

    def _observe_start(self, previous, previous_count) -> None:
        """A counter sample is a baseline until two usable polls agree on setup."""
        current = self.snapshot
        count = self._start_counter
        if (previous_count is None or count is None or not current.program_file
                or current.program_file != previous.program_file
                or current.tool != previous.tool or current.tools != previous.tools
                or current.offsets != previous.offsets
                or current.program_units != previous.program_units
                or manual_block_reason(previous) or manual_block_reason(current)
                or not previous.all_homed or not current.all_homed):
            self._eligible_start = None
        elif count != previous_count:
            self._eligible_start = count if count == previous_count + 1 and count > 0 else None

    def run_program(self, start_request: int) -> CommandResult:
        # Consume before mode selection. An uncertain outcome cannot be retried.
        eligible, self._eligible_start = self._eligible_start, None

        def act():
            if eligible is None or start_request != eligible:
                return "no fresh Cycle Start request"
            self._mode(self._lc.MODE_AUTO)
            self._hold_mode()
            self._cmd.auto(self._lc.AUTO_RUN, 0)
        return self._run("run_program", f"request={start_request}",
                         manual_block_reason(self._snap), act)

    def abort(self) -> CommandResult:
        def act():
            self._cmd.abort()
            self._disarm_probe()
            if self._probe_run is not None:     # a cut-short cycle measured nothing
                from machine.interface import ProbeResult  # noqa: PLC0415
                self._probe_result = ProbeResult(self._probe_run["id"], False, (),
                                                 "Probe cycle aborted")
                self._probe_run = None
        return self._run("abort", "", "" if self._connected else "not connected", act)

    def set_dry_run(self, on: bool) -> CommandResult:
        """Write the HAL request; HAL decides whether it latches. The applied
        state is read back into snapshot.dry_run on the next poll. Disarming
        is accepted in any state, also with stale data (like abort), and in
        LIVE brings back the M3 E-stop trip if the spindle is still commanded."""
        def act():
            if not DRY_RUN_NAMES <= self._bound:
                return "dry run is not wired in this profile's HAL"
            if not on:
                self._comp[REQUEST_PIN] = False
                self._dry_run_requested_at = None
                return None
            if self._comp[REQUEST_PIN] and not self._get(ACTIVE_PIN, False):
                # Still high from before an E-stop or machine off: no edge
                # would reach the latch. Release it; the next arm is an edge.
                self._comp[REQUEST_PIN] = False
                self._dry_run_requested_at = None
                return "dry run was dropped by HAL (E-stop or machine off): arm again"
            self._comp[REQUEST_PIN] = True
            self._dry_run_requested_at = self._clock()
            return None
        if on:
            block = dry_run_arm_block_reason(self._snap)
        else:
            block = "" if self._connected else "not connected"
        return self._run("set_dry_run", "on" if on else "off", block, act,
                         spindle_stop=not on)

    def set_single_block(self, on: bool) -> CommandResult:
        def act():
            if "mill-single-block" not in getattr(self, "_bound", ()):
                return "HAL signal mill-single-block not available"
            self._comp["mill-single-block"] = bool(on)
        return self._run("set_single_block", str(on), link_block_reason(self._snap), act)

    # ------------------------------------------------------ tools / offsets
    def _mdi_as(self, command: str, gcode: str, block: str) -> CommandResult:
        def act():
            self._mode(self._lc.MODE_MDI)
            self._hold_mode()
            self._cmd.mdi(gcode)
        return self._run(command, gcode, block, act)

    def _to_program_units(self, value_in: float) -> float:
        return value_in * 25.4 if self._snap.program_units == "G21" else value_in

    def _write_tools(self, number: int, entry: Optional[ToolEntry]) -> Optional[str]:
        """Rewrite the tool table from the controller's table and reload it."""
        if self._ini.linear_units not in ("inch", "in"):
            return f"machine units are {self._ini.linear_units or 'unknown'}, not inch"
        if not self._ini.tool_table:
            return "INI has no [EMCIO] TOOL_TABLE"
        # A failed display read must never authorize rebuilding an empty table.
        path = self._ini.tool_table
        cached = self._file_cache.get(path)
        try:
            with open(path, encoding="utf-8") as source:
                text = source.read()
        except (OSError, UnicodeError):
            return "cannot read the tool table before saving"
        previous = parse_tool_table(text)
        records = sum(bool(line.partition(";")[0].strip()) for line in text.splitlines())
        if records != len(previous):
            return "tool table has duplicate or unreadable records"
        if cached is None or cached[1] != previous:
            self._file_cache.pop(path, None)
            return "tool table changed or unavailable: refresh before editing"
        controller = {t.number: (t.z_offset_in, t.diameter_in) for t in self._snap.tools}
        if controller != {n: (t.z_in, t.diameter_in) for n, t in previous.items()}:
            return "tool table and controller disagree: reconcile before editing"
        try:
            write_atomically(path, edit_tool_record(text, number, entry))
        except (OSError, ValueError) as exc:
            return f"tool table not saved: {exc}"
        self._file_cache.pop(path, None)
        # A failed acknowledgement cannot tell us whether the controller
        # applied the file. Never roll back or issue a second reload here.
        message = "tool table saved, controller reload unconfirmed"
        try:
            self._cmd.load_tool_table()
            status = self._cmd.wait_complete(ACK_TIMEOUT_S)
        except TimeoutError as exc:
            raise TimeoutError(message) from exc
        except Exception as exc:  # LinuxCNC binding errors vary by version
            return f"{message}: {exc}"
        if status == -1:
            raise TimeoutError(message)
        if status != self._lc.RCS_DONE:
            return f"{message} (status {status})"
        return None

    def set_tool(self, entry: ToolEntry) -> CommandResult:
        def act():
            why = tool_entry_problem(entry)
            if why:
                return why
            return self._write_tools(entry.number, entry)
        return self._run("set_tool", f"T{entry.number} Z{entry.z_offset_in:.4f} "
                         f"D{entry.diameter_in:.4f}", table_edit_block_reason(self._snap), act)

    def delete_tool(self, number: int) -> CommandResult:
        def act():
            if number == self._snap.tool:
                return "tool is in the spindle"
            if number not in {t.number for t in self._snap.tools}:
                return f"T{number} not in the table"
            return self._write_tools(number, None)
        return self._run("delete_tool", f"T{number}", table_edit_block_reason(self._snap), act)

    def change_tool(self, number: int) -> CommandResult:
        if number not in {t.number for t in self._snap.tools}:
            return self._finish("change_tool", f"T{number}", CommandStatus.REJECTED,
                                f"T{number} not in the table")
        return self._mdi_as("change_tool", f"M6 T{number} G43", mdi_block_reason(self._snap))

    def confirm_tool_change(self, expected: int) -> CommandResult:
        def act():
            self._comp["tool-changed"] = True
        return self._run("confirm_tool_change", f"T{expected}",
                         tool_change_confirm_block_reason(self._snap, expected), act)

    def select_wcs(self, name: str) -> CommandResult:
        if name not in WCS_NAMES:
            return self._finish("select_wcs", name, CommandStatus.REJECTED,
                                f"unknown coordinate system {name}")
        return self._mdi_as("select_wcs", name, mdi_block_reason(self._snap))

    def set_work_offset(self, name: str, values_in: dict) -> CommandResult:
        if name not in WCS_NAMES or not values_in or any(a not in (0, 1, 2) for a in values_in):
            return self._finish("set_work_offset", name, CommandStatus.REJECTED,
                                "unknown coordinate system or no axis values")
        words = " ".join(f"{'XYZ'[a]}{self._to_program_units(v):.6f}"
                         for a, v in sorted(values_in.items()))
        return self._mdi_as("set_work_offset", f"G10 L2 P{WCS_NAMES.index(name) + 1} {words}",
                            mdi_block_reason(self._snap))

    def clear_g92(self) -> CommandResult:
        return self._mdi_as("clear_g92", "G92.1", mdi_block_reason(self._snap))

    # -- probing (machine/probing.py) -----------------------------------------
    def probe_config(self):
        from machine.probing import ProbeConfig  # noqa: PLC0415
        return self._probe_cfg or ProbeConfig()

    def _probe_inputs(self, pins: tuple) -> dict:
        readings = {p.name: p.value for p in pins if p.bound}
        cfg = self.probe_config()
        out = {}
        for sid, pin, present in (("I12", "probe-work", cfg.work_probe),
                                  ("I13", "probe-tool", cfg.tool_setter)):
            raw = readings.get(pin)
            out[sid] = (ProbeInput(present=True, active=None if raw is None else bool(raw))
                        if present else ProbeInput())
        return out

    def probe_cycle(self, kind: str, settings=None) -> CommandResult:
        from machine.probing import (  # noqa: PLC0415
            BORE, OUTSIDE_KINDS, SELECT_PINS, TOOL_KINDS, ProbeSettings, bore_call_line,
            call_line, outside_call_line, probe_block_reason, select_for, tip_diameter,
            setter_top_in, tool_call_line)
        settings = settings or ProbeSettings()
        cfg = self.probe_config()
        block = manual_block_reason(self._snap) or probe_block_reason(
            self._snap, self.mode, cfg, settings, self._ini.limits or None, kind)
        units = self._snap.program_units
        if not block and not SELECT_PINS <= self._bound:
            block = "probe select is not wired in HAL (R17)"
        if block:
            line = kind
        elif kind in TOOL_KINDS:
            line = tool_call_line(cfg, settings, units, setter_top_in(self._ini.limits))
        elif kind == BORE:
            line = bore_call_line(settings, units)
        elif kind in OUTSIDE_KINDS:
            line = outside_call_line(kind, settings, units,
                                     tip_diameter(self._snap, cfg) or 0.0)
        else:
            line = call_line(settings, units, kind)

        select = select_for(kind)

        def act():
            self._mode(self._lc.MODE_MDI)
            self._hold_mode()
            self._comp["probe-select"] = select     # latched for the whole cycle
            self._cmd.mdi(line)
            self._probe_run = {"t0": self._clock(), "started": False, "id": "",
                               "kind": kind, "units": units, "select": select}
            self._probe_result = None
        r = self._run("probe_cycle", line, block, act)
        if r.ok:
            self._probe_run["id"] = r.request_id
        return r

    def _probe_track(self, now: float, msgs: list, pins: tuple) -> bool:
        """Follow the running cycle; when the interpreter is idle again, read
        LinuxCNC's own probe result. Returns whether a cycle is running."""
        run = self._probe_run
        if run is None:
            return False
        lc, st = self._lc, self._stat
        from machine.interface import ProbeResult  # noqa: PLC0415
        from machine.probing import (  # noqa: PLC0415
            SELECT_TOOL, SELECT_WORK, TOOL_KINDS, cycle_for, release_fault, selection_fault)
        readings = {p.name: p.value for p in pins if p.bound}
        work, tool = readings.get("probe-work"), readings.get("probe-tool")
        select = readings.get("probe-select")
        cfg = self.probe_config()
        fault = selection_fault(select, work, tool)
        if not fault and run["select"] != select:
            fault = "Probe selection changed during the cycle: aborted"
        if not fault and ((work is None and (cfg.work_probe or select == SELECT_WORK))
                          or (tool is None and (cfg.tool_setter or select == SELECT_TOOL))
                          or readings.get("probe-fault") is None):
            fault = "Probe contact or fault reading unavailable: aborted"
        if not fault and readings["probe-fault"]:
            fault = "HAL probe fault during the cycle: aborted"
        if fault:
            # A GUI read failure need not have triggered a HAL abort.
            try:
                self._cmd.abort()
            except Exception:  # noqa: BLE001
                pass
            self._disarm_probe()
            self._probe_result = ProbeResult(run["id"], False, (), fault)
            self._probe_run = None
            msgs.append(fault)
            return False
        # "soft limit" / "limit switch": the line that names the axis and value
        # ("Exceeded POSITIVE soft limit (0.00010) on joint 2") must not be lost
        # behind the generic "Joint must be unhomed, jogged into limits" after it.
        words = ("probe", "setter", "contact", "abort", "soft limit", "limit switch")
        run.setdefault("errors", []).extend(
            m for m in msgs if any(w in m.lower() for w in words))
        run.setdefault("other", []).extend(msgs)
        busy = st.interp_state != lc.INTERP_IDLE or st.queue > 0 or not st.inpos
        if busy:
            run["started"] = True
            run["idle_at"] = None
            return True
        if not run["started"] and now - run["t0"] < PROBE_START_TIMEOUT_S \
                and not run["other"]:
            return True                       # not picked up yet (an error ends it)
        tripped = bool(getattr(st, "probe_tripped", False)) and run["started"]
        # The controller can retain the fast trip after an external abort.
        # Compound cycles have their own contact reports below.
        marker = None
        if run["kind"] in TOOL_KINDS:
            marker = "mill_second_touch_ok"
        elif cycle_for(run["kind"]) is not None:
            marker = "mill_work_slow_touch_ok"
        if marker and tripped and not any(marker in m for m in run["other"]):
            tripped = False
            if not run["other"]:
                run["incomplete"] = "Probe interrupted or slow contact unconfirmed"
        if not tripped and not run["errors"]:
            # The operator message can arrive a poll after the interpreter idles.
            run["idle_at"] = run.get("idle_at") or now
            if now - run["idle_at"] < PROBE_MESSAGE_GRACE_S:
                return True
        from machine.probing import (  # noqa: PLC0415
            BORE, OUTSIDE_KINDS, parse_bore_message, parse_outside_message)
        contacts = ()
        if tripped and run["kind"] in OUTSIDE_KINDS:
            found = [c for c in (parse_outside_message(m, run["units"], run["kind"])
                                 for m in run["other"]) if c is not None]
            contacts = found[-1] if found else ()
            tripped = bool(contacts)
        if tripped and run["kind"] == BORE:
            # The bore result is the subroutine's DEBUG line, not one probe move.
            found = [c for c in (parse_bore_message(m, run["units"]) for m in run["other"])
                     if c is not None]
            contacts = found[-1] if found else ()
            tripped = bool(contacts)
        raw = getattr(st, "probed_position", None) if tripped else None
        pos = tuple(raw[:3]) if isinstance(raw, (tuple, list)) else ()
        if tripped and (len(pos) != 3 or not all(
                type(v) in (int, float) and isfinite(v) for v in pos)):
            tripped, pos, contacts = False, (), ()
            run["errors"].append("Probe position incomplete or invalid")
        error = "" if tripped else (run["errors"][-1] if run["errors"] else
                                    run["other"][-1] if run["other"] else
                                    run.get("incomplete", "probe cycle ended without a contact"))
        stuck = release_fault(run["select"], work, tool) if tripped else ""
        if stuck:
            tripped, pos, contacts, error = False, (), (), stuck
            msgs.append(stuck)
        if tripped and "controller_error" in run:
            tripped, pos, contacts = False, (), ()
            error = "Probe result invalid after controller error: " + run["controller_error"]
            msgs.append(error)
        if tripped and (run.get("monitoring_gap") or self._clock() - now > STALE_AFTER_S):
            tripped, pos, contacts = False, (), ()
            error = "Probe result invalid after stale controller status"
            msgs.append(error)
        self._disarm_probe()
        self._probe_result = ProbeResult(run["id"], tripped, pos, error, contacts)
        self._probe_run = None
        return False

    def _disarm_probe(self) -> None:
        """probe-select back to 0 (none) on every exit of a cycle."""
        if self._comp is not None and "probe-select" in getattr(self, "_bound", ()):
            try:
                self._comp["probe-select"] = 0
            except Exception:  # noqa: BLE001 - disarming must never raise
                pass


def _rejected(reason: str):
    from machine.interface import CommandStatus
    return CommandStatus.REJECTED, reason
