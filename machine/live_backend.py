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
  through a GUI HAL component whose pins are named by register ID, e.g.
  ``mill-gui.i09-estop-ok``. Board pins are bound in reviewed HAL files, never
  here. Pause/resume/step are owned by HAL (lathe pattern); the GUI only
  dispatches the validated idle start.
* No widget drives a raw output. M/S/O rows are read for diagnostics only.

Requested interface items are listed in agent-sync/claude-gui.md.
"""

from __future__ import annotations

import configparser
import time
from dataclasses import replace
from typing import Optional

from machine.cycle import ProgramState
from machine.interface import (
    AxisState, CommandResult, Freshness, MachineBackend, MachineSnapshot,
    OperatingMode, PanelState, PowerState, StatusInput, link_block_reason,
    manual_block_reason,
)
from machine.jog import JogMode
from machine.signals import BY_ID, MANDATORY_STATUS, OPTIONAL_STATUS

STALE_AFTER_S = 0.5
ACK_TIMEOUT_S = 2.0
HAL_COMPONENT = "mill-gui"


def hal_pin_name(signal_id: str) -> str:
    """Logical GUI component pin for a register row, e.g. i09-estop-ok."""
    return f"{signal_id.lower()}-{BY_ID[signal_id].name}"


def ini_profile(ini_path: str) -> Optional[str]:
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cp.read(ini_path)
        return cp.get("MILL_GUI", "PROFILE", fallback=None)
    except configparser.Error:
        return None


class LiveBackend(MachineBackend):
    def __init__(self, mode: OperatingMode, linuxcnc_module=None, hal_module=None,
                 clock=time.monotonic) -> None:
        if mode is OperatingMode.OFFLINE:
            raise ValueError("LiveBackend serves SIM or LIVE only")
        super().__init__(mode)
        self._clock = clock
        self._lc = linuxcnc_module
        self._hal = hal_module
        self._stat = self._cmd = self._err = None
        self._comp = None
        self._connected = False
        self._last_ok = -1e9
        self._seq = 0
        self._start_request = 0
        self._connect_error = ""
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
            self._stat, self._cmd = stat, self._lc.command()
            self._err = self._lc.error_channel()
            self._comp = self._make_component()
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
        comp = self._hal.component(HAL_COMPONENT)
        for sid in MANDATORY_STATUS + OPTIONAL_STATUS + ("I10", "I11", "I12", "I13"):
            comp.newpin(hal_pin_name(sid), self._hal.HAL_BIT, self._hal.HAL_IN)
            comp.newpin(hal_pin_name(sid) + "-valid", self._hal.HAL_BIT, self._hal.HAL_IN)
        for sid in ("P00", "P01", "P02", "P05", "P06"):
            comp.newpin(hal_pin_name(sid), self._hal.HAL_S32, self._hal.HAL_IN)
        for sid in ("P03", "P04"):
            comp.newpin(hal_pin_name(sid), self._hal.HAL_FLOAT, self._hal.HAL_IN)
        comp.newpin("jog-velocity-mode", self._hal.HAL_BIT, self._hal.HAL_OUT)
        comp.newpin("start-request", self._hal.HAL_S32, self._hal.HAL_IN)
        comp.ready()
        return comp

    @property
    def connect_error(self) -> str:
        return self._connect_error

    # -- polling -------------------------------------------------------------
    @property
    def snapshot(self) -> MachineSnapshot:
        return self._snap

    def poll(self) -> MachineSnapshot:
        now = self._clock()
        if not self._connected:
            self._snap = replace(self._snap, connected=False, freshness=Freshness.MISSING,
                                 fault_reason=self._connect_error or "not connected")
            return self._snap
        try:
            self._stat.poll()
            self._last_ok = now
            self._seq += 1
            self._snap = self._build(now)
        except Exception as e:  # noqa: BLE001
            self._connected = False
            self._connect_error = f"connection lost: {e}"
            self._snap = replace(self._snap, connected=False, freshness=Freshness.MISSING,
                                 fault_reason=self._connect_error)
        if self._connected and now - self._last_ok > STALE_AFTER_S:
            self._snap = replace(self._snap, freshness=Freshness.STALE)
        return self._snap

    def _pin(self, sid: str, suffix: str = "", default=None):
        if self._comp is None:
            return default
        try:
            return self._comp[hal_pin_name(sid) + suffix]
        except Exception:  # noqa: BLE001
            return default

    def _status_input(self, sid: str) -> StatusInput:
        if self._comp is None:
            return StatusInput(False, False, None)
        valid = bool(self._pin(sid, "-valid", False))
        raw = self._pin(sid)
        if raw is None:
            return StatusInput(False, False, None)
        healthy = (not raw) if sid in ("I14", "I16") else bool(raw)   # fault inputs
        return StatusInput(True, valid, healthy if valid else None)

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
        elif st.task_mode == lc.MODE_AUTO and st.interp_state != lc.INTERP_IDLE:
            pstate = ProgramState.RUNNING
        else:
            pstate = ProgramState.IDLE
        g5x = tuple(st.g5x_offset[:3])
        g92 = tuple(st.g92_offset[:3])
        tlo = tuple(st.tool_offset[:3])
        axes = []
        for i in range(3):
            m = st.actual_position[i]
            axes.append(AxisState(
                machine_in=m, work_in=m - g5x[i] - g92[i] - tlo[i],
                homed=bool(st.homed[i]),
                moving=abs(st.joint[i]["velocity"]) > 1e-9 if hasattr(st, "joint") else False,
            ))
        statuses = {sid: self._status_input(sid) for sid in MANDATORY_STATUS + OPTIONAL_STATUS}
        if self._comp is not None:
            try:
                self._start_request = int(self._comp["start-request"])
            except Exception:  # noqa: BLE001
                pass
        units = "G21" if "G21" in " ".join(f"G{g/10:g}" for g in st.gcodes if g > 0) else "G20"
        msgs = []
        while self._err is not None:
            e = self._err.poll()
            if not e:
                break
            msgs.append(str(e[1]))
        return MachineSnapshot(
            mode=self.mode, sequence=self._seq, timestamp=now, connected=True,
            freshness=Freshness.FRESH, power=power, program_state=pstate,
            axes=tuple(axes), work_offset_in=tuple(a + b for a, b in zip(g5x, g92)),
            program_units=units, program_file=st.file, program_line=st.motion_line,
            current_feed_in_min=st.current_vel * 60.0,
            spindle_rpm_cmd=st.spindle[0]["speed"] if st.spindle else 0.0,
            tool=st.tool_in_spindle, statuses=statuses,
            panel=PanelState(connected=self._comp is not None,
                             jog_mode=self._snap.panel.jog_mode),
            pending_start_request=self._start_request, messages=tuple(msgs),
        )

    # -- commands --------------------------------------------------------------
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
            self._cmd.state(self._lc.STATE_ESTOP_RESET)
            self._wait()
        return self._run("estop_reset", "", link_block_reason(self._snap), act)

    def machine_on(self) -> CommandResult:
        def act():
            self._cmd.state(self._lc.STATE_ON)
            self._wait()
        return self._run("machine_on", "", link_block_reason(self._snap), act)

    def machine_off(self) -> CommandResult:
        def act():
            self._cmd.state(self._lc.STATE_OFF)
        return self._run("machine_off", "", "" if self._connected else "not connected", act)

    def home_all(self) -> CommandResult:
        def act():
            self._mode(self._lc.MODE_MANUAL)
            self._cmd.teleop_enable(0)
            self._cmd.home(-1)
        return self._run("home_all", "", manual_block_reason(self._snap), act)

    def set_jog_mode(self, mode: JogMode) -> CommandResult:
        def act():
            if self._comp is None:
                return "GUI HAL component unavailable"
            self._comp["jog-velocity-mode"] = mode is JogMode.VELOCITY
            self._snap = replace(self._snap, panel=replace(self._snap.panel, jog_mode=mode))
        return self._run("set_jog_mode", mode.value, link_block_reason(self._snap), act)

    def mdi(self, command: str) -> CommandResult:
        def act():
            self._mode(self._lc.MODE_MDI)
            self._cmd.mdi(command)
        return self._run("mdi", command, manual_block_reason(self._snap), act)

    def touch_off(self, axis: int, value_in: float) -> CommandResult:
        # G10 L20 interprets the value in the interpreter's active units.
        val = value_in * 25.4 if self._snap.program_units == "G21" else value_in
        return self.mdi(f"G10 L20 P0 {'XYZ'[axis]}{val:.6f}")

    def spindle(self, direction: int, rpm: float) -> CommandResult:
        def act():
            if direction == 0:
                self._cmd.spindle(self._lc.SPINDLE_OFF)
            else:
                d = self._lc.SPINDLE_FORWARD if direction > 0 else self._lc.SPINDLE_REVERSE
                self._cmd.spindle(d, rpm)
        block = manual_block_reason(self._snap) if direction else ""
        return self._run("spindle", f"dir={direction} rpm={rpm:g}", block, act)

    def load_program(self, path: str) -> CommandResult:
        def act():
            if self._snap.program_state in (ProgramState.RUNNING, ProgramState.PAUSED):
                return "program active"
            self._mode(self._lc.MODE_AUTO)
            self._cmd.program_open(path)
        return self._run("load_program", path, link_block_reason(self._snap), act)

    def run_program(self, start_request: int) -> CommandResult:
        def act():
            if start_request != self._start_request:
                return "no fresh Cycle Start request"
            self._mode(self._lc.MODE_AUTO)
            self._cmd.auto(self._lc.AUTO_RUN, 0)
        return self._run("run_program", f"request={start_request}",
                         manual_block_reason(self._snap), act)

    def abort(self) -> CommandResult:
        def act():
            self._cmd.abort()
        return self._run("abort", "", "" if self._connected else "not connected", act)

    def set_single_block(self, on: bool) -> CommandResult:
        return self._finish("set_single_block", str(on), *_rejected(
            "single block is owned by HAL in SIM/LIVE (interface request R4)"))

    def probe_cycle(self, kind: str) -> CommandResult:
        return self._finish("probe_cycle", kind, *_rejected(
            "probing not qualified (PROJECT_PLAN PR1-PR5)"))


def _rejected(reason: str):
    from machine.interface import CommandStatus
    return CommandStatus.REJECTED, reason
