"""Offline mock backend: a simulated XYZ mill plus a simulated fixed panel.

Explicitly selected (``--mode offline``). It never imports linuxcnc or hal and
cannot establish any live output. It stands in for both LinuxCNC and the
future HAL panel chain so the GUI can be developed and tested on any PC.

The simulated panel is driven through the ``panel_*`` methods (on-screen
simulated controls and tests). Faults, stale data and link loss are injected
through ``inject_*``/``set_status``/``disconnect``/``reconnect``.
"""

from __future__ import annotations

import math
import time
from dataclasses import replace
from typing import Callable, Optional

from machine import constants as C
from machine.program_subset import forward_problem, spindle_problem
from machine.cycle import CycleAction, CycleLogic, ProgramState
from machine.gcode_sim import Reader, detect_initial_units, numbered_lines
from machine.interface import (
    AxisState, CommandResult, Diagnostic, DryRunState, Freshness, MachineBackend,
    MachineSnapshot, OperatingMode, OverrideChannel, PanelState, PowerState,
    ProbeInput, StatusInput, manual_block_reason, mdi_block_reason, override_limits_block_reason, home_block_reason, touch_off_block_reason, motion_block_reason,
    link_block_reason, OffsetTable, ToolEntry, WCS_NAMES, table_edit_block_reason,
    tool_change_confirm_block_reason, tool_entry_problem,
)
from machine.dry_run_hal import dry_run_arm_block_reason
from machine.jog import WHEEL_STOP_TIMEOUT_S, JogController, JogMode
from machine.panel_decode import (
    FEED_RANGE, SPINDLE_RANGE, PotCalibration, SelectorDecoder, code_contacts,
    fraction_to_norm, override_fraction,
)
from machine.signals import MANDATORY_STATUS, OPTIONAL_STATUS, ABSENT_SWITCHES, SHARED_HOME_LIMITS

MAX_DT = 0.2


class _Axis:
    def __init__(self, i: int) -> None:
        self.lo, self.hi = C.TRAVEL_IN[i]
        self.vmax = C.MAX_VELOCITY_IN_S[i]
        self.amax = C.MAX_ACCEL_IN_S2[i]
        self.pos = C.POWER_UP_POSITION_IN[i]
        self.target = self.pos
        self.vel = 0.0
        self.homed = False
        self.vel_mode = False
        self.last_count_t = -1e9

    @property
    def moving(self) -> bool:
        return abs(self.vel) > 1e-9 or abs(self.target - self.pos) > 1e-9

    def clamp(self, v: float) -> float:
        if not self.homed:
            return v          # LinuxCNC soft limits apply only after homing
        return min(self.hi, max(self.lo, v))

    def stop(self) -> None:
        """Decelerate to rest; drop remaining travel."""
        d = self.vel * abs(self.vel) / (2 * self.amax)
        self.target = self.clamp(self.pos + d)

    def step(self, dt: float, vlimit: Optional[float] = None) -> None:
        vlim = self.vmax if vlimit is None else min(vlimit, self.vmax)
        err = self.target - self.pos
        if abs(err) < 1e-9 and abs(self.vel) < 1e-6:
            self.pos, self.vel = self.target, 0.0
            return
        v_des = math.copysign(min(vlim, math.sqrt(2 * self.amax * abs(err))), err)
        dv = self.amax * dt
        self.vel = min(self.vel + dv, v_des) if v_des > self.vel else max(self.vel - dv, v_des)
        new = self.pos + self.vel * dt
        if (self.target - self.pos) * (self.target - new) <= 0:
            self.pos, self.vel = self.target, 0.0
        else:
            self.pos = new


class MockBackend(MachineBackend):
    def __init__(self, clock: Callable[[], float] = time.monotonic, *,
                 positive_home: bool = False) -> None:
        # Factory uses F06. Direct synthetic fixtures retain their zero datum.
        self._home_in = tuple(hi for _, hi in C.TRAVEL_IN) if positive_home else C.HOME_IN
        super().__init__(OperatingMode.OFFLINE)
        self._clock = clock
        self._t = clock()
        self._seq = 0
        self._axes = [_Axis(i) for i in range(3)]
        self._offset = [0.0, 0.0, 0.0]        # effective: active WCS + G92 + tool length
        self._wcs = [[0.0, 0.0, 0.0] for _ in WCS_NAMES]
        self._wcs_index = 0
        self._g92 = [0.0, 0.0, 0.0]
        self._tlo = 0.0
        self._dry_run = False                 # HAL dry-run-active model
        self._power = PowerState.ESTOP
        self._fault = ""
        self._homing_until: Optional[float] = None
        # One positive limit/home switch per axis (F06). Offline the switches
        # are only made by inject_limit(); homing does not need them here.
        self._limit = [False, False, False]
        self._limit_override = False
        self._connected = True
        self._stale = False
        self._timeout_next = False
        self._messages: list[str] = []
        # panel
        self._wheels = [0, 0, 0]
        self._compound_axes: tuple = ()
        self._compound_counts = [0, 0, 0]
        # Raw panel readings, decoded per the panel contract each cycle.
        self._cal = {"feed": PotCalibration(), "spindle": PotCalibration()}
        self._pot_volts = {"feed": self._cal["feed"].center,      # center detent = 100 %
                           "spindle": self._cal["spindle"].center}
        self._knob_contacts = code_contacts(2)
        self._rapid_contacts = code_contacts(4)
        self._knob_dec = SelectorDecoder()
        self._rapid_dec = SelectorDecoder()
        self._knob: Optional[int] = None       # decoded, usable only when stable
        self._rapid_code: Optional[int] = None
        self._req_frac = {"feed": None, "spindle": None}
        self._applied = {"feed": 1.0, "spindle": 1.0, "rapid": 1.0}
        self._start_btn = False
        self._pause_btn = False
        self._jog = JogController()
        self._cycle = CycleLogic()
        self._start_request = 0
        self._consumed_request = 0
        # status inputs: mandatory present and healthy by default
        self._status = {sid: StatusInput(True, True, True) for sid in MANDATORY_STATUS}
        self._status.update({sid: StatusInput(False, False, None) for sid in OPTIONAL_STATUS})
        self._probes = {"I12": ProbeInput(), "I13": ProbeInput()}
        # Offline probing model: machine Z (gauge line) at which the work probe
        # touches the part, and at which a tool touches the setter. None = no
        # contact anywhere.
        self.sim_surface_z: Optional[float] = None
        self.sim_setter_z: Optional[float] = None
        # Or a block: (xmin, xmax, ymin, ymax, ztop) in machine inches for the
        # probe TIP CENTRE (the part grown by the tip radius). Contact inside it.
        self.sim_block: Optional[tuple] = None
        # Or a bore: (cx, cy, r) machine inches, r for the tip CENTRE (bore radius
        # minus tip radius). Contact outside the circle.
        self.sim_bore: Optional[tuple] = None
        # Devices that read contact whatever the geometry: a bumped or stuck
        # probe (R17 wrong-device and failure-to-release tests).
        self.sim_stray: set = set()
        self._probe_run: Optional[dict] = None
        self._probe_result = None
        self._probe_select = 0                  # R17: 0 none, 1 work, 2 setter
        # spindle / coolant / tool
        self._spindle_dir = 0
        self._rpm = 0.0
        self._coolant = False          # flood requested by the program (M8)
        self._mist = False             # M7 requested (review D: pumps are manual)
        self._tool = 0
        # Same placeholder as config/sim/tool.tbl.
        self._tools = {1: ToolEntry(1, 1.0, 0.25, "sim end mill placeholder")}
        self._tc_request: Optional[int] = None     # M6 waiting for the operator
        self._tc_g43 = False          # manual change applies G43; program M6 does not
        self._dwell_until: Optional[float] = None
        self._units = "G20"
        # program
        self._program_path = ""
        self._program_text: list[str] = []      # run order (pattern calls expanded)
        self._program_src: list[int] = []       # source line of each entry
        self._program_source = ""
        self._prog_state = ProgramState.IDLE
        self._single_block = False
        self._reader: Optional[Reader] = None
        self._line_idx = 0
        self._path: list[tuple] = []     # remaining machine-coordinate points
        self._path_speed = 0.0           # in/s, override not applied
        self._path_rapid = False
        self._current_line = 0
        self._decode_panel(self._t)
        self._snap = self._build_snapshot()

    # ======================================================================
    # Polling
    # ======================================================================
    @property
    def snapshot(self) -> MachineSnapshot:
        return self._snap

    def poll(self) -> MachineSnapshot:
        now = self._clock()
        dt = max(0.0, min(MAX_DT, now - self._t))
        self._t = now
        self._simulate(now, dt)
        if self._connected and not self._stale:
            self._seq += 1
            self._snap = self._build_snapshot()
        elif not self._connected:
            self._snap = replace(self._snap, connected=False,
                                 freshness=Freshness.MISSING,
                                 panel=replace(self._snap.panel, connected=False),
                                 messages=self._drain())
        else:
            self._snap = replace(self._snap, freshness=Freshness.STALE,
                                 messages=self._drain())
        return self._snap

    def _drain(self) -> tuple:
        m, self._messages = tuple(self._messages), []
        return m

    def _msg(self, text: str) -> None:
        self._messages.append(text)

    # ======================================================================
    # Simulation
    # ======================================================================
    def _program_state(self) -> ProgramState:
        if self._prog_state is ProgramState.FAULTED:
            return ProgramState.FAULTED
        if self._power is not PowerState.ON:
            return ProgramState.NOT_READY
        return self._prog_state

    def _simulate(self, now: float, dt: float) -> None:
        live_snap = self._live()
        # Decode raw panel readings, then apply overrides.
        self._decode_panel(now)
        self._update_overrides()
        # Homing.
        if self._homing_until is not None and now >= self._homing_until:
            for i, ax in enumerate(self._axes):
                ax.pos = ax.target = self._home_in[i]
                ax.vel = 0.0
                ax.homed = True
            self._homing_until = None
            self._msg("Homing complete")
        # Panel buttons (only while the panel link is up).
        if self._connected:
            state = live_snap.program_state
            reason = motion_block_reason(live_snap)
            for ev in self._cycle.update(self._start_btn, self._pause_btn, now,
                                         state, reason):
                self._on_cycle_event(ev)
        # Wheels.
        at_rest = not any(a.moving for a in self._axes)
        self._jog.apply_pending_if_rest(at_rest and not any(
            now - a.last_count_t < WHEEL_STOP_TIMEOUT_S for a in self._axes))
        jog_block = (manual_block_reason(live_snap) if self._connected
                     else "panel disconnected")
        if self._homing_until is not None:
            jog_block = "homing"
        # Compound jog: routed axes take the GUI's cumulative counts in place
        # of their own wheel (the HAL muxes in SIM do the same).
        raw = tuple(self._compound_counts[i] if i in self._compound_axes else self._wheels[i]
                    for i in range(3))
        reqs = self._jog.process(raw, self._knob,
                                 eligible=not jog_block, reason=jog_block)
        for r in reqs:
            ax = self._axes[r.axis]
            requested = ax.target + r.distance_in
            target = ax.clamp(requested)
            # LinuxCNC 2.9 axis.c consumes an out-of-range increment
            # without replacing an already accepted target.
            if r.mode is JogMode.INCREMENTAL and target != requested:
                continue
            ax.vel_mode = r.mode is JogMode.VELOCITY
            ax.target = target
            ax.last_count_t = now
        # Velocity mode: wheel stopped -> decelerate, drop unused counts.
        for ax in self._axes:
            if ax.vel_mode and ax.moving and now - ax.last_count_t > WHEEL_STOP_TIMEOUT_S:
                ax.stop()
                ax.vel_mode = False
        # Program motion.
        if self._prog_state is ProgramState.RUNNING and self._power is PowerState.ON:
            self._advance_program(dt)
        elif self._path and self._prog_state in (ProgramState.PAUSED, ProgramState.STEP_WAIT):
            self._step_program_hold(dt)
        else:
            for ax in self._axes:
                ax.step(dt, self._probe_vlimit(ax))
        self._probe_step()
        # Mandatory status lost while moving: stop everything.
        if status_lost(self._status) and any(a.moving for a in self._axes):
            for ax in self._axes:
                ax.stop()

    def _decode_panel(self, now: float) -> None:
        self._knob_dec.update(self._knob_contacts, now)
        # P06: only a stable single contact may command the wheels.
        self._knob = self._knob_dec.code if self._knob_dec.state == "ok" else None
        self._rapid_code = self._rapid_dec.update(self._rapid_contacts, now)
        for name, rng in (("feed", FEED_RANGE), ("spindle", SPINDLE_RANGE)):
            norm = self._cal[name].normalize(self._pot_volts[name])
            self._req_frac[name] = override_fraction(norm, rng)

    def _update_overrides(self) -> None:
        # Invalid readings hold the last valid applied value (request R7).
        for name in ("feed", "spindle"):
            if self._req_frac[name] is not None:
                self._applied[name] = self._req_frac[name]
        if self._rapid_code in C.RAPID_SELECT_CODES:
            self._applied["rapid"] = C.RAPID_SELECT_CODES[self._rapid_code]

    def _on_cycle_event(self, ev) -> None:
        if ev.action is None:
            self._msg(f"Panel {ev.button}: {ev.reason}")
        elif ev.action is CycleAction.START_REQUEST:
            self._start_request += 1
            self._msg("Cycle Start: awaiting GUI validation")
        elif ev.action is CycleAction.RESUME:
            self._prog_state = ProgramState.RUNNING
            self._msg("Cycle resumed")
        elif ev.action is CycleAction.STEP:
            self._prog_state = ProgramState.RUNNING
            self._msg("Single block: advancing one block")
        elif ev.action is CycleAction.HOLD:
            self._prog_state = ProgramState.PAUSED
            for ax in self._axes:
                ax.stop()
            self._msg("Feed hold")

    # -- program execution -------------------------------------------------
    def _step_program_hold(self, dt: float) -> None:
        """Brake along the current simulated segment without entering the next."""
        axes = self._axes
        delta = [end - ax.pos for ax, end in zip(axes, self._path[0])]
        remaining = math.hypot(*delta)
        speed = math.hypot(*(ax.vel for ax in axes))
        if remaining == 0 or speed == 0:
            for ax in axes:
                ax.target, ax.vel = ax.pos, 0.0
            return
        direction = [v / remaining for v in delta]
        accel = min(ax.amax / abs(d) for ax, d in zip(axes, direction) if d)
        duration = min(dt, speed / accel)
        end_speed = max(0.0, speed - accel * duration)
        travel = (speed + end_speed) * duration / 2
        for ax, d, end in zip(axes, direction, self._path[0]):
            ax.pos = ax.target = end if travel >= remaining else ax.pos + d * travel
            ax.vel = 0.0 if travel >= remaining else d * end_speed

    def _advance_program(self, dt: float) -> None:
        if self._tc_request is not None:          # program M6 waits for the operator
            return
        if self._dwell_until is not None:
            if self._clock() < self._dwell_until:
                return
            self._dwell_until = None
        if not self._path:
            if not self._next_block():
                return
        if self._path_rapid:
            speed = min(C.RAPID_VELOCITY_IN_S) * self._applied["rapid"]
        else:
            speed = self._path_speed * self._applied["feed"]
        budget = speed * dt
        pos = [a.pos for a in self._axes]
        while self._path and budget > 0:
            tgt = self._path[0]
            d = math.dist(pos, tgt)
            if d <= budget:
                pos = list(tgt)
                budget -= d
                self._path.pop(0)
            else:
                pos = [p + (t - p) * budget / d for p, t in zip(pos, tgt)]
                budget = 0
        for ax, p in zip(self._axes, pos):
            # per-axis velocity component, so a hold decelerates along the path
            ax.vel = 0.0 if not self._path or dt <= 0 else (p - ax.pos) / dt
            ax.pos = ax.target = p
        if not self._path and self._single_block and self._line_idx < len(self._program_text):
            self._prog_state = ProgramState.STEP_WAIT

    def _next_block(self) -> bool:
        """Load the next block with motion. Returns False at program end."""
        while self._line_idx < len(self._program_text):
            raw = self._program_text[self._line_idx]
            blk = self._reader.read_line(self._program_src[self._line_idx], raw,
                                         hold_change_from=self._tool)
            self._current_line = blk.line
            if blk.tool_change is not None:
                self._spindle_dir = 0
            if blk.tool_change is not None and blk.tool_change != self._tool:
                n = blk.tool_change
                if n not in self._tools:
                    self._fault_program(f"Line {blk.line}: T{n} not in the tool table")
                    return False
                self._tc_request = n
                self._tc_g43 = False
                self._msg(f"Line {blk.line}: tool change: insert T{n}, then confirm")
                return False
            # A held request returns above. Read that same line after confirmation.
            self._line_idx += 1
            if blk.units:
                self._units = blk.units
            if blk.spindle is not None:
                self._spindle_dir = blk.spindle
            if blk.rpm is not None:
                self._rpm = blk.rpm
            self._apply_coolant(blk)
            if blk.unsupported:
                self._msg(f"Line {blk.line}: not simulated by mock: {', '.join(blk.unsupported)}")
            if blk.end_program:
                # Motion and dwell on this block precede M2/M30. Never fetch
                # another source line after the final block completes.
                self._line_idx = len(self._program_text)
                if not blk.moves and not blk.dwell_s:
                    break
            if blk.dwell_s:
                self._dwell_until = self._clock() + blk.dwell_s
                return False
            if blk.moves:
                m = blk.moves[-1] if len(blk.moves) == 1 else blk.moves[0]
                pts = []
                for mv in blk.moves:
                    pts += mv.points if mv.kind == "arc" else [mv.end]
                self._path = [tuple(p + o for p, o in zip(pt, self._offset)) for pt in pts]
                for p in self._path:   # soft-limit check
                    for i, ax in enumerate(self._axes):
                        if ax.homed and not (ax.lo - 1e-9 <= p[i] <= ax.hi + 1e-9):
                            self._fault_program(f"Line {blk.line}: {'XYZ'[i]} beyond soft limit")
                            return False
                self._path_rapid = m.kind == "rapid"
                self._path_speed = max(m.feed_in_min, 0.0) / 60.0
                if not self._path_rapid and self._path_speed <= 0:
                    self._fault_program(f"Line {blk.line}: feed move with F0")
                    return False
                return True
            if self._single_block and blk.text.strip():
                self._prog_state = ProgramState.STEP_WAIT
                return False
        self._prog_state = ProgramState.IDLE
        self._current_line = 0
        self._spindle_dir = 0
        self._coolant_off()                 # M2/M30 end: coolant off, as LinuxCNC
        self._msg("Program complete")
        return False

    def _fault_program(self, why: str) -> None:
        self._prog_state = ProgramState.IDLE
        self._path = []
        self._spindle_dir = 0
        self._coolant_off()
        for axis in self._axes:
            axis.stop()
        self._msg(f"Program stopped: {why}")

    # ======================================================================
    # Snapshot
    # ======================================================================
    def _build_snapshot(self, publish: bool = True) -> MachineSnapshot:
        axes = tuple(AxisState(machine_in=a.pos, work_in=a.pos - o, homed=a.homed,
                               moving=a.moving, velocity_in_s=a.vel, on_limit=lim)
                     for a, o, lim in zip(self._axes, self._offset, self._limit))
        panel = PanelState(
            wheel_counts=tuple(self._wheels),
            knob_detent=self._knob,
            knob_state=self._knob_dec.state,
            jog_mode=self._jog.mode,
            pending_jog_mode=self._jog.pending_mode,
            jog_block_reason=self._jog.last_reject_reason,
            feed=OverrideChannel(self._req_frac["feed"], self._applied["feed"],
                                 self._req_frac["feed"] is not None),
            spindle=OverrideChannel(self._req_frac["spindle"], self._applied["spindle"],
                                    self._req_frac["spindle"] is not None),
            rapid=OverrideChannel(C.RAPID_SELECT_CODES.get(self._rapid_code),
                                  self._applied["rapid"],
                                  self._rapid_code in C.RAPID_SELECT_CODES),
            rapid_code=self._rapid_code,
            rapid_state=self._rapid_dec.state,
            start_pressed=self._start_btn,
            pause_pressed=self._pause_btn,
            connected=self._connected,
        )
        running_spindle = self._spindle_dir != 0 and self._power is PowerState.ON
        rpm_cmd = self._rpm * self._applied["spindle"] if running_spindle else 0.0
        on = self._power is PowerState.ON
        diag = {
            "M01": Diagnostic(round(self._axes[0].pos, 6), None, "in cmd"),
            "M03": Diagnostic(round(self._axes[1].pos, 6), None, "in cmd"),
            "M05": Diagnostic(round(self._axes[2].pos, 6), None, "in cmd"),
            "S01": Diagnostic(round(rpm_cmd), None, "rpm"),
            "S02": Diagnostic(self._spindle_dir if running_spindle else 0, None, "dir"),
            "O00": Diagnostic(running_spindle and not self._dry_run, None,
                              "(inhibited)" if running_spindle and self._dry_run else ""),
            "O01": Diagnostic(on, None, ""),
            "O02": Diagnostic(on, None, ""),
            "O03": Diagnostic(on, None, ""),
            "O04": Diagnostic(None, None, "spare"),
            "O05": Diagnostic(None, None, "spare"),
            "I15": Diagnostic(None, None, "spare"),
        }
        for sid, axis in zip(SHARED_HOME_LIMITS, axes):
            diag[sid] = Diagnostic(measured="home switch tripped" if axis.on_limit else "home switch clear")
        for sid in ABSENT_SWITCHES:
            diag[sid] = Diagnostic(measured="not fitted")
        prog_state = self._program_state()
        feed_now = (self._path_speed * self._applied["feed"] * 60.0
                    if prog_state is ProgramState.RUNNING and not self._path_rapid else 0.0)
        return MachineSnapshot(
            mode=OperatingMode.OFFLINE,
            sequence=self._seq,
            timestamp=self._t,
            connected=self._connected,
            freshness=Freshness.FRESH if self._connected else Freshness.MISSING,
            power=self._power,
            program_state=prog_state,
            fault_reason=self._fault or status_reason(self._status),
            axes=axes,
            work_offset_in=tuple(self._offset),
            program_units=self._units,
            program_file=self._program_path,
            program_line=self._current_line,
            single_block=self._single_block,
            current_feed_in_min=feed_now,
            spindle_rpm_cmd=rpm_cmd,
            spindle_dir=self._spindle_dir if running_spindle else 0,
            flood_requested=self._coolant, mist_requested=self._mist,
            tool=self._tool,
            tools=tuple(self._tools[n] for n in sorted(self._tools)),
            tool_change_request=self._tc_request,
            offsets=OffsetTable(
                wcs=tuple(tuple(w) for w in self._wcs),
                wcs_live=tuple(True for _ in WCS_NAMES),
                active_index=self._wcs_index, g92=tuple(self._g92),
                tool_length_in=self._tlo,
                source_note="Offline mock: every system is simulated in memory"),
            active_wcs=WCS_NAMES[self._wcs_index],
            statuses=dict(self._status),
            probes=self._probe_inputs(),
            probe_busy=self._probe_run is not None,
            probe_select=self._probe_select,
            limits_overridden=self._limit_override,
            probe_result=self._probe_result,
            panel=panel,
            diagnostics=diag,
            pending_start_request=self._start_request,
            messages=self._drain() if publish else (),
            dry_run=DryRunState(available=True, active=self._dry_run,
                                spindle_inhibited=self._dry_run),
        )

    # ======================================================================
    # Commands
    # ======================================================================
    def _live(self) -> MachineSnapshot:
        """Gate against the current internal state, not a stale snapshot."""
        s = self._build_snapshot(publish=False)
        if self._stale:
            s = replace(s, freshness=Freshness.STALE)
        return s

    # Power changes go through this property so that, as in HAL, leaving ON
    # (E-stop, machine off, a limit or I09 trip) drops the dry run.
    @property
    def _power(self) -> PowerState:
        return self.__power

    @_power.setter
    def _power(self, value: PowerState) -> None:
        self.__power = value
        if value is not PowerState.ON:
            self._dry_run = False

    def _maybe_timeout(self) -> None:
        if self._timeout_next:
            self._timeout_next = False
            raise TimeoutError("no acknowledgement (injected)")

    def estop(self) -> CommandResult:
        def act():
            self._power = PowerState.ESTOP
            self._halt_all()
        # E-stop is always accepted locally, even with stale data.
        return self._run("estop", "", "", act)

    def estop_reset(self) -> CommandResult:
        def act():
            self._maybe_timeout()
            if self._power is not PowerState.ESTOP:
                return "not in E-stop"
            if not self._status["I09"].permits:
                return f"I09 {self._status['I09'].describe()}"
            self._power = PowerState.OFF
        return self._run("estop_reset", "", link_block_reason(self._live()), act)

    def machine_on(self) -> CommandResult:
        def act():
            self._maybe_timeout()
            if self._power is not PowerState.OFF:
                return "reset E-stop first"
            r = status_reason(self._status)
            if r:
                return r
            if any(self._limit) and not self._limit_override:
                return "a limit switch is made: override limits, then jog off it"
            self._power = PowerState.ON
        return self._run("machine_on", "", link_block_reason(self._live()), act)

    def machine_off(self) -> CommandResult:
        def act():
            if self._power is PowerState.ON:
                self._power = PowerState.OFF
                self._halt_all()
        # A stop is accepted on stale data, but with the link lost it cannot
        # reach the controller, so it must not report success (as LiveBackend).
        return self._run("machine_off", "", "" if self._connected else "not connected", act)

    def home_all(self) -> CommandResult:
        def act():
            self._maybe_timeout()
            for ax in self._axes:
                ax.homed = False
            self._homing_until = self._clock() + C.HOMING_TIME_S
        return self._run("home_all", "", home_block_reason(self._live()), act)

    def compound_unavailable_reason(self) -> str:
        return ""

    def set_compound_route(self, axes: tuple) -> CommandResult:
        def act():
            if any(a not in (0, 1, 2) for a in axes) or len(set(axes)) != len(axes):
                return "invalid compound axes"
            self._compound_axes = tuple(axes)
            self._compound_counts = [0, 0, 0]
            # Rebase every channel before the next jog cycle: the count source
            # changed, and the jump must not become motion (HAL: jog inhibit).
            self._jog.disable()
            return None
        block = link_block_reason(self._live())
        if axes:
            block = block or manual_block_reason(self._live())
        return self._run("set_compound_route", ",".join(map(str, axes)), block, act)

    def set_compound_counts(self, totals: tuple) -> None:
        self._compound_counts = [int(v) for v in totals]

    def set_jog_mode(self, mode: JogMode) -> CommandResult:
        def act():
            at_rest = not any(a.moving for a in self._axes)
            if not self._jog.request_mode(mode, at_rest):
                self._msg(f"Jog mode {mode.value} pending until axes stop")
        return self._run("set_jog_mode", mode.value, link_block_reason(self._live()), act)

    def mdi(self, command: str) -> CommandResult:
        def act():
            why = forward_problem(command)
            if why:
                return why
            self._maybe_timeout()
            rd = Reader(tuple(a.pos - o for a, o in zip(self._axes, self._offset)),
                        self._units, self._offset, lambda block: self._apply_modal(block, commit=False))
            blk = rd.read_line(0, command)
            if blk.unsupported:
                return f"not simulated by mock: {', '.join(blk.unsupported)}"
            if blk.tool_change is not None:
                return "M6 from MDI is not simulated by mock: use the Tools tab"
            if blk.wcs_index is not None or blk.tlo_tool is not None:
                self._apply_modal(blk)
            if blk.units:
                self._units = blk.units
            if blk.spindle is not None:
                self._spindle_dir = blk.spindle
            if blk.rpm is not None:
                self._rpm = blk.rpm
            self._apply_coolant(blk)
            for mv in blk.moves:
                for i, ax in enumerate(self._axes):
                    ax.target = ax.clamp(mv.end[i] + self._offset[i])
        return self._run("mdi", command, mdi_block_reason(self._live()), act)

    def _apply_coolant(self, blk) -> None:
        if blk.coolant is not None:
            self._coolant = blk.coolant
        if blk.mist is not None:
            self._mist = blk.mist

    def _coolant_off(self) -> None:
        self._coolant = self._mist = False

    def _apply_modal(self, blk, *, commit=True) -> list:
        """Resolve the motion frame. MDI must validate the entire block before commit."""
        index = self._wcs_index if blk.wcs_index is None else blk.wcs_index
        length = self._tlo
        if blk.tlo_tool is not None:
            n = self._tool if blk.tlo_tool == -1 else blk.tlo_tool
            if commit and n and n not in self._tools:
                self._msg(f"Line {blk.line}: H{n} not in the tool table: length 0")
            length = self._tools[n].z_offset_in if n in self._tools else 0.0
        offset = self._effective_offset(index, length)
        if commit:
            self._wcs_index, self._tlo, self._offset = index, length, offset
        return list(offset)

    def _effective_offset(self, index, length) -> list:
        w = self._wcs[index]
        return [w[i] + self._g92[i] + (length if i == 2 else 0.0) for i in range(3)]

    def _recompute_offset(self) -> None:
        self._offset = self._effective_offset(self._wcs_index, self._tlo)

    def touch_off(self, axis: int, value_in: float) -> CommandResult:
        def act():
            # G10 L20: set the active system so the current point reads value_in.
            ax = self._axes[axis]
            extra = self._g92[axis] + (self._tlo if axis == 2 else 0.0)
            self._wcs[self._wcs_index][axis] = ax.pos - value_in - extra
            self._recompute_offset()
        return self._run("touch_off", f"{'XYZ'[axis]}={value_in:.6f}in",
                         touch_off_block_reason(self._live()), act)

    def spindle(self, direction: int, rpm: float) -> CommandResult:
        def act():
            why = spindle_problem(direction, rpm)
            if why:
                return why
            if direction and not (C.SPINDLE_MIN_RPM <= rpm <= C.SPINDLE_MAX_RPM):
                return f"rpm outside {C.SPINDLE_MIN_RPM}-{C.SPINDLE_MAX_RPM}"
            self._spindle_dir = direction
            self._rpm = rpm if direction else self._rpm
        block = manual_block_reason(self._live()) if direction else ""
        return self._run("spindle", f"dir={direction} rpm={rpm:g}", block, act)

    def load_program(self, path: str) -> CommandResult:
        def act():
            if self._prog_state in (ProgramState.RUNNING, ProgramState.PAUSED,
                                    ProgramState.STEP_WAIT):
                return "program active"
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except OSError as e:
                return f"cannot read: {e}"
            self._program_path = path
            rows = numbered_lines(text)     # CAM pattern calls expanded
            self._program_text = [raw for _n, raw in rows]
            self._program_src = [n for n, _raw in rows]
            self._program_source = text
            if detect_initial_units(text) is None:
                self._msg("Program does not declare G20/G21 before its first move")
        return self._run("load_program", path, link_block_reason(self._live()), act)

    def run_program(self, start_request: int) -> CommandResult:
        def act():
            if start_request != self._start_request or start_request <= self._consumed_request:
                return "no fresh Cycle Start request"
            self._consumed_request = start_request
            if not self._program_text:
                return "no program loaded"
            why = forward_problem(self._program_source)
            if why:
                return why
            if not all(a.homed for a in self._axes):
                return "machine not homed"
            if self._prog_state is not ProgramState.IDLE:
                return f"program {self._prog_state.value}"
            self._reader = Reader(tuple(a.pos - o for a, o in zip(self._axes, self._offset)),
                                  self._units, self._offset, self._apply_modal)
            self._line_idx = 0
            self._path = []
            self._prog_state = ProgramState.RUNNING
        return self._run("run_program", f"request={start_request}",
                         manual_block_reason(self._live()), act)

    def abort(self) -> CommandResult:
        def act():
            self._halt_all()
            self._probe_select = 0
            if self._tc_request is not None:
                self._msg(f"Tool change to T{self._tc_request} cancelled")
                self._tc_request = None
        return self._run("abort", "", "" if self._connected else "not connected", act)

    def set_dry_run(self, on: bool) -> CommandResult:
        """Same rules as the HAL latch (config/*/dry-run): arm only with the
        machine on and no program active; disarm always; leaving ON drops it."""
        def act():
            if not on:
                self._dry_run = False
                return None
            why = dry_run_arm_block_reason(self._live())
            if why:
                return why
            self._dry_run = True
            return None
        return self._run("set_dry_run", "on" if on else "off",
                         "" if not on else link_block_reason(self._live()), act)

    def set_single_block(self, on: bool) -> CommandResult:
        def act():
            self._single_block = on
            # Same as LinuxCNC SIM (LiveBackend): paused + single block = step wait.
            if not on and self._prog_state is ProgramState.STEP_WAIT:
                self._prog_state = ProgramState.PAUSED
            elif on and self._prog_state is ProgramState.PAUSED:
                self._prog_state = ProgramState.STEP_WAIT
        return self._run("set_single_block", str(on), link_block_reason(self._live()), act)

    # ------------------------------------------------------ tools / offsets
    def set_tool(self, entry: ToolEntry) -> CommandResult:
        def act():
            why = tool_entry_problem(entry)
            if why:
                return why
            self._tools[entry.number] = entry
            if entry.number == self._tool:
                self._msg(f"T{entry.number} is in the spindle: its new length applies "
                          "at the next G43 or tool change")
        return self._run("set_tool", f"T{entry.number} Z{entry.z_offset_in:.4f} "
                         f"D{entry.diameter_in:.4f}", table_edit_block_reason(self._live()), act)

    def delete_tool(self, number: int) -> CommandResult:
        def act():
            if number == self._tool:
                return "tool is in the spindle"
            if number not in self._tools:
                return f"T{number} not in the table"
            del self._tools[number]
        return self._run("delete_tool", f"T{number}", table_edit_block_reason(self._live()), act)

    def change_tool(self, number: int) -> CommandResult:
        """M6 T<n> G43: like LinuxCNC, wait for the operator to confirm."""
        def act():
            if number not in self._tools:
                return f"T{number} not in the table"
            if self._tc_request is not None:
                return f"tool change to T{self._tc_request} already waiting"
            self._spindle_dir = 0                     # M6 stops the spindle
            self._tc_request = number
            self._tc_g43 = True
            self._msg(f"Tool change: insert T{number}, then confirm")
        return self._run("change_tool", f"M6 T{number} G43",
                         mdi_block_reason(self._live()), act)

    def confirm_tool_change(self, expected: int) -> CommandResult:
        def act():
            n = self._tc_request
            self._tc_request = None
            self._tool = n
            if self._tc_g43:
                self._tlo = self._tools[n].z_offset_in if n in self._tools else 0.0
                self._recompute_offset()
        return self._run("confirm_tool_change", f"T{expected}",
                         tool_change_confirm_block_reason(self._live(), expected), act)

    def select_wcs(self, name: str) -> CommandResult:
        def act():
            if name not in WCS_NAMES:
                return f"unknown coordinate system {name}"
            self._wcs_index = WCS_NAMES.index(name)
            self._recompute_offset()
        return self._run("select_wcs", name, mdi_block_reason(self._live()), act)

    def set_work_offset(self, name: str, values_in: dict) -> CommandResult:
        def act():
            if name not in WCS_NAMES:
                return f"unknown coordinate system {name}"
            if not values_in or any(a not in (0, 1, 2) for a in values_in):
                return "no axis values"
            for a, v in values_in.items():
                self._wcs[WCS_NAMES.index(name)][a] = float(v)
            self._recompute_offset()
        args = name + " " + " ".join(f"{'XYZ'[a]}{v:.4f}" for a, v in sorted(values_in.items()))
        return self._run("set_work_offset", args, mdi_block_reason(self._live()), act)

    def clear_g92(self) -> CommandResult:
        def act():
            self._g92 = [0.0, 0.0, 0.0]
            self._recompute_offset()
        return self._run("clear_g92", "G92.1", mdi_block_reason(self._live()), act)

    # ------------------------------------------------------------ probing
    def probe_config(self):
        from machine.probing import ProbeConfig
        return ProbeConfig(work_probe=self._probes["I12"].present,
                           tool_setter=self._probes["I13"].present,
                           work_probe_tool=C.WORK_PROBE_TOOL,
                           setter_xy=C.SETTER_XY, setter_zero_z=C.SETTER_ZERO_Z,
                           setter_search_in=C.SETTER_SEARCH_IN,
                           setter_ref_tool=C.SETTER_REF_TOOL,
                           setter_ref_length=C.SETTER_REF_LENGTH)

    def _work_contact(self) -> bool:
        if not self._probes["I12"].present:
            return False
        x, y, z = (a.pos for a in self._axes[:3])
        if self.sim_bore is not None:
            cx, cy, r = self.sim_bore
            if (x - cx) ** 2 + (y - cy) ** 2 >= r * r - 1e-12:
                return True
        if self.sim_block is not None:
            x0, x1, y0, y1, top = self.sim_block
            if x0 - 1e-12 <= x <= x1 + 1e-12 and y0 - 1e-12 <= y <= y1 + 1e-12 \
                    and z <= top + 1e-12:
                return True
        return self.sim_surface_z is not None and z <= self.sim_surface_z + 1e-12

    def _contact_point(self, axis: int, direction: int) -> Optional[float]:
        """Where on ``axis`` the tip first touches, moving in ``direction``."""
        if self.sim_bore is not None and axis < 2:
            cx, cy, r = self.sim_bore
            other = self._axes[1 - axis].pos - (cy if axis == 0 else cx)
            half = math.sqrt(max(0.0, r * r - other * other))
            return (cx if axis == 0 else cy) + direction * half
        if self.sim_block is not None:
            x0, x1, y0, y1, top = self.sim_block
            return ((x0, x1), (y0, y1), (top, top))[axis][0 if direction > 0 else 1]
        return self.sim_surface_z

    def _probe_inputs(self) -> dict:
        out = {"I12": replace(self._probes["I12"], active=self._work_contact()
                              or "I12" in self.sim_stray)}
        p = self._probes["I13"]
        out["I13"] = replace(p, active=self._setter_contact() or "I13" in self.sim_stray)
        return out

    def _raw_contacts(self) -> tuple:
        """(work, tool) as the HAL inputs would read them. The geometric work
        contact needs the work probe in the spindle: the model is its tip."""
        work = "I12" in self.sim_stray or (self._tool == C.WORK_PROBE_TOOL
                                           and self._work_contact())
        tool = "I13" in self.sim_stray or self._setter_contact()
        return work, tool

    def probe_cycle(self, kind: str, settings=None) -> CommandResult:
        from dataclasses import replace as _replace
        from machine.probing import (BORE, OUTSIDE_KINDS, TOOL_KINDS, Cycle, ProbeSettings,
                                     cycle_for, outside_search, probe_block_reason,
                                     select_for)
        settings = settings or ProbeSettings()
        live = self._live()
        cfg = self.probe_config()
        block = manual_block_reason(live) or probe_block_reason(
            live, self.mode, cfg, settings, C.TRAVEL_IN, kind)

        def act():
            run = {"settings": settings, "phase": "search", "trip": None, "id": "",
                   "device": "I12", "pre": [], "post_z": None}
            if kind == BORE:
                x0, y0 = self._axes[0].pos, self._axes[1].pos
                run.update(cycle=cycle_for("x_plus"), phase="bore_move", bore={
                    "contacts": {}, "steps": [
                        ("probe", "x_plus"), ("move", 0, lambda c: x0),
                        ("probe", "x_minus"),
                        ("move", 0, lambda c: (c["x_plus"] + c["x_minus"]) / 2),
                        ("probe", "y_plus"), ("move", 1, lambda c: y0),
                        ("probe", "y_minus"),
                        ("move", 1, lambda c: (c["y_plus"] + c["y_minus"]) / 2)]},
                    settings=_replace(settings, retract_in=settings.latch_in))
            elif kind in OUTSIDE_KINDS:
                run.update(cycle=cycle_for("x_plus"), phase="bore_move",
                           bore=self._outside_plan(kind, settings, cfg),
                           settings=_replace(settings,
                                             search_in=outside_search(kind, settings),
                                             retract_in=settings.latch_in))
            elif kind in TOOL_KINDS:
                # Like o<mill_probe_tool>: top of Z, over the setter, search down.
                run.update(cycle=Cycle("tool", "Tool length", 2, -1), device="I13",
                           settings=_replace(settings, search_in=cfg.setter_search_in),
                           phase="pre", post_z=C.TRAVEL_IN[2][1],
                           pre=[{2: C.TRAVEL_IN[2][1]},
                                {0: cfg.setter_xy[0], 1: cfg.setter_xy[1]}])
            else:
                run["cycle"] = cycle_for(kind)
            run["select"] = select_for(kind)
            self._probe_select = run["select"]      # latched for the cycle
            self._probe_run = run
            self._probe_result = None
            if run["phase"] == "search":
                self._probe_begin_search()
        r = self._run("probe_cycle", kind, block, act)
        if r.ok:
            self._probe_run["id"] = r.request_id
        return r

    def _outside_plan(self, kind: str, settings, cfg) -> dict:
        """Steps as o<mill_probe_boss> / o<mill_probe_corner> run them (machine)."""
        from machine.probing import BOSS
        o, off = settings.outside, self._offset
        tip = self._tools.get(self._tool)
        tip_d = tip.diameter_in if tip else 0.0
        x0, y0 = self._axes[0].pos, self._axes[1].pos
        clear, depth = o.clear_z_in + off[2], o.probe_z_in + off[2]
        steps = [("guard", clear) if self._axes[2].pos > clear else
                 ("move", 2, lambda c: clear)]

        def side(key, fx, fy):
            return [("move", 0, fx), ("move", 1, fy), ("guard", depth), ("probe", key),
                    ("release",), ("move", 2, lambda c: clear)]
        if kind == BOSS:
            reach = o.size_in / 2 + tip_d / 2 + o.margin_in
            cx = lambda c: (c["x_minus"] + c["x_plus"]) / 2          # noqa: E731
            cy = lambda c: (c["y_minus"] + c["y_plus"]) / 2          # noqa: E731
            steps += side("x_minus", lambda c: x0 + reach, lambda c: y0)
            steps += side("x_plus", lambda c: x0 - reach, lambda c: y0)
            steps += side("y_minus", cx, lambda c: y0 + reach)
            steps += side("y_plus", cx, lambda c: y0 - reach)
            steps += [("move", 0, cx), ("move", 1, cy)]
            keys = ("x_minus", "x_plus", "y_minus", "y_plus")
        else:
            dx, dy = o.dirs
            kx = "x_plus" if dx > 0 else "x_minus"
            ky = "y_plus" if dy > 0 else "y_minus"
            steps += side(kx, lambda c: x0, lambda c: y0 + dy * o.size_in)
            steps += side(ky, lambda c: x0 + dx * o.size_in, lambda c: y0)
            steps += [("move", 0, lambda c: x0), ("move", 1, lambda c: y0)]
            keys = (kx, ky)
        return {"contacts": {}, "steps": steps,
                "result": lambda c: tuple(c[k] - off[0 if k[0] == "x" else 1] for k in keys)}

    def _probe_begin_search(self) -> None:
        run = self._probe_run
        c = run["cycle"]
        ax = self._axes[c.axis]
        run["phase"] = "search"
        ax.target = ax.clamp(ax.pos + c.direction * run["settings"].search_in)

    def _setter_contact(self) -> bool:
        return bool(self._probes["I13"].present and self.sim_setter_z is not None
                    and self._axes[2].pos <= self.sim_setter_z + 1e-12)

    def _probe_vlimit(self, ax) -> Optional[float]:
        run = self._probe_run
        if run is not None and run["phase"] == "guard" and ax is self._axes[2]:
            return run["settings"].fast_in_min / 60.0      # guarded descent: G38.3 at fast
        if run is None or run["phase"] not in ("search", "slow") \
                or ax is not self._axes[run["cycle"].axis]:
            return None
        st = run["settings"]
        return (st.fast_in_min if run["phase"] == "search" else st.slow_in_min) / 60.0

    def _probe_step(self) -> None:
        """Advance the offline cycle: (moves), G38.3, back off, slow, retract."""
        run = self._probe_run
        if run is None:
            return
        from machine.probing import selection_fault
        fault = selection_fault(self._probe_select, *self._raw_contacts())
        if fault:                                  # as HAL probe-fault -> halui.abort
            for a in self._axes:
                a.target, a.vel = a.pos, 0.0
            self._probe_finish(False, fault)
            return
        c, st = run["cycle"], run["settings"]
        ax = self._axes[c.axis]
        phase = run["phase"]
        tool = run["device"] == "I13"
        if phase == "bore_move":
            if not any(a.moving for a in self._axes):
                self._bore_next()
            return
        if phase == "guard":
            if self._raw_contacts()[0]:
                for a in self._axes:
                    a.target, a.vel = a.pos, 0.0
                self._probe_finish(False, "Probe: obstructed during the descent at the "
                                   "approach point")
            elif not any(a.moving for a in self._axes):
                self._bore_next()
            return
        if phase == "pre":
            if any(a.moving for a in self._axes):
                return
            if run["pre"]:
                for i, v in run["pre"].pop(0).items():
                    self._axes[i].target = self._axes[i].clamp(v)
            else:
                self._probe_begin_search()
            return
        if phase in ("search", "slow"):
            work_hit, tool_hit = self._raw_contacts()
            if tool_hit if tool else work_hit:              # only the selected device
                hit = self.sim_setter_z if tool else self._contact_point(c.axis, c.direction)
                if hit is not None:
                    ax.pos = hit                   # stops at the contact
                ax.vel = 0.0
                run["trip"] = ax.pos
                if phase == "search":
                    ax.target = ax.clamp(ax.pos - c.direction * st.latch_in)
                    run["phase"] = "back"
                else:
                    ax.target = ax.clamp(run["post_z"] if tool else
                                         ax.pos - c.direction * st.retract_in)
                    run["phase"] = "retract"
            elif not ax.moving:
                who = "Tool setter" if tool else "Probe"
                if tool:
                    ax.target = ax.clamp(run["post_z"])
                self._probe_finish(False, f"{who}: no contact within the search distance"
                                   if phase == "search" else
                                   f"{who}: no contact on the slow pass")
        elif not ax.moving:
            if phase == "back":
                run["phase"] = "slow"
                ax.target = ax.clamp(ax.pos + c.direction * 2 * st.latch_in)
            else:
                self._probe_finish(True, "")

    def _bore_next(self) -> None:
        from machine.probing import cycle_for
        run = self._probe_run
        b = run["bore"]
        if not b["steps"]:
            self._probe_finish(True, "", bore_done=True)
            return
        step = b["steps"].pop(0)
        if step[0] == "probe":
            run["cycle"] = cycle_for(step[1])
            self._probe_begin_search()
        elif step[0] == "guard":
            self._axes[2].target = self._axes[2].clamp(step[1])
            run["phase"] = "guard"
        elif step[0] == "release":
            if self._raw_contacts()[0]:
                self._probe_finish(False, "Probe: still reads contact after backing away, "
                                   "not lifting")
            else:
                self._bore_next()
        else:
            _, axis, target = step
            self._axes[axis].target = self._axes[axis].clamp(target(b["contacts"]))
            run["phase"] = "bore_move"

    def _probe_finish(self, ok: bool, error: str, bore_done: bool = False) -> None:
        from machine.interface import ProbeResult
        run = self._probe_run
        if run.get("bore") is not None and ok and not bore_done:
            run["bore"]["contacts"][run["cycle"].key] = run["trip"]
            run["phase"] = "bore_move"             # the next step once at rest
            return
        self._probe_run = None
        from machine.probing import release_fault
        select, self._probe_select = self._probe_select, 0      # disarm on every exit
        stuck = release_fault(select, *self._raw_contacts()) if ok else ""
        if stuck:
            ok, bore_done, error = False, False, stuck
        if bore_done:
            c = run["bore"]["contacts"]
            o = self._offset
            contacts = run["bore"]["result"](c) if "result" in run["bore"] else (
                c["x_plus"] - o[0], c["x_minus"] - o[0], c["y_plus"] - o[1],
                c["y_minus"] - o[1])
            pos = tuple(a.pos for a in self._axes[:3])
            self._probe_result = ProbeResult(run["id"], True, pos, "", contacts)
            return
        pos = [a.pos for a in self._axes[:3]]
        if ok:
            pos[run["cycle"].axis] = run["trip"]
        pos = tuple(pos)
        self._probe_result = ProbeResult(run["id"], ok, pos if ok else (), error)
        if error:
            self._msg(error)

    def _halt_all(self) -> None:
        if self._prog_state in (ProgramState.RUNNING, ProgramState.PAUSED,
                                ProgramState.STEP_WAIT):
            self._msg("Program aborted")
        self._prog_state = ProgramState.IDLE
        self._path = []
        self._dwell_until = None
        self._current_line = 0
        self._homing_until = None
        self._coolant_off()
        self._spindle_dir = 0
        if self._probe_run is not None:
            self._probe_finish(False, "Probe cycle aborted")
        for ax in self._axes:
            ax.stop()

    # ======================================================================
    # Simulated panel and fault injection (offline only)
    # ======================================================================
    def panel_turn(self, axis: int, counts: int) -> None:
        """Turn a simulated wheel. Counts accumulate like a hardware counter
        even when jogging is not permitted (they are then discarded)."""
        self._wheels[axis] += int(counts)

    def panel_set_knob(self, detent: Optional[int]) -> None:
        """Turn the jog selector to a throw (None = no contact closed)."""
        self._knob_contacts = code_contacts(detent)

    def panel_set_knob_contacts(self, contacts: tuple) -> None:
        self._knob_contacts = tuple(bool(c) for c in contacts)

    def panel_set_rapid(self, code: Optional[int]) -> None:
        self._rapid_contacts = code_contacts(code)

    def panel_set_rapid_contacts(self, contacts: tuple) -> None:
        self._rapid_contacts = tuple(bool(c) for c in contacts)

    def panel_set_feed(self, norm: Optional[float]) -> None:
        """Feed pot position 0..1 (0.5 = center detent); None = no signal."""
        self._set_pot("feed", norm)

    def panel_set_spindle(self, norm: Optional[float]) -> None:
        self._set_pot("spindle", norm)

    def panel_set_pot_volts(self, name: str, volts: Optional[float]) -> None:
        self._pot_volts[name] = volts

    def panel_set_override(self, name: str, fraction: float) -> None:
        """Convenience: place a pot where it requests ``fraction``."""
        rng = FEED_RANGE if name == "feed" else SPINDLE_RANGE
        self._set_pot(name, fraction_to_norm(fraction, rng))

    def _set_pot(self, name: str, norm: Optional[float]) -> None:
        cal = self._cal[name]
        if norm is None:
            self._pot_volts[name] = None
            return
        norm = min(1.0, max(0.0, norm))
        if norm <= 0.5:
            v = cal.low + (cal.center - cal.low) * norm / 0.5
        else:
            v = cal.center + (cal.high - cal.center) * (norm - 0.5) / 0.5
        self._pot_volts[name] = v

    def panel_buttons(self, start: Optional[bool] = None, pause: Optional[bool] = None) -> None:
        if start is not None:
            self._start_btn = start
        if pause is not None:
            self._pause_btn = pause

    def _expire_start(self) -> None:
        # Preserve the monotonic request count, but never grant an old
        # request after a fault, even if it clears between display polls.
        self._consumed_request = self._start_request
        self._cycle.start.reset()
        # Discard wheel counts even if the fault clears before the next poll.
        self._jog.disable()

    def set_status(self, sid: str, st: StatusInput) -> None:
        self._status[sid] = st
        if sid in MANDATORY_STATUS and not st.permits:
            self._expire_start()
            if sid == "I09":
                self._power = PowerState.ESTOP
                self._halt_all()
            elif self._prog_state is ProgramState.RUNNING:
                self._prog_state = ProgramState.PAUSED
                for ax in self._axes:
                    ax.stop()
                self._msg(f"{sid} {st.describe()}: motion held")

    def set_probe(self, sid: str, probe: ProbeInput) -> None:
        self._probes[sid] = probe

    def override_limits(self) -> CommandResult:
        def act():
            self._maybe_timeout()
            self._limit_override = True
            self._msg("Limits overridden: jog off the switch, then Home All")
        return self._run("override_limits", "", override_limits_block_reason(self._live()), act)

    def inject_limit(self, axis: int, made: bool) -> None:
        """Offline stand-in for an axis reaching (or leaving) its switch. As in
        LinuxCNC, making a switch drops machine power and stops motion, and
        the axis must be re-homed; leaving it clears the override."""
        was = self._limit[axis]
        self._limit[axis] = made
        if made and not was:
            if self._power is PowerState.ON:
                self._power = PowerState.OFF
            self._halt_all()
            self._axes[axis].homed = False
            self._msg(f"{'XYZ'[axis]} limit switch made: machine off")
        if not any(self._limit):
            self._limit_override = False

    def inject_stale(self, stale: bool) -> None:
        if stale:
            self._expire_start()
        self._stale = stale

    def inject_command_timeout(self) -> None:
        self._timeout_next = True

    def poll_failed(self, reason: str) -> MachineSnapshot:
        self.disconnect()
        self._snap = replace(self._snap, connected=False, freshness=Freshness.MISSING,
                             panel=replace(self._snap.panel, connected=False),
                             fault_reason=reason, messages=())
        return self._snap

    def disconnect(self) -> None:
        """Simulate link loss. The machine side stops jog motion; the panel
        is gone; every command is rejected until reconnect."""
        self._connected = False
        self._expire_start()
        self._cycle.reset()
        self._coolant_off()      # no request survives link loss: needs a fresh M8
        for ax in self._axes:
            if ax.vel_mode or self._prog_state is not ProgramState.RUNNING:
                ax.stop()

    def reconnect(self) -> None:
        """Restore the link. Wheels rebase and buttons need a fresh release;
        nothing that happened while disconnected is replayed."""
        self._connected = True
        self._jog.disable()
        self._cycle.reset()


def status_reason(statuses: dict) -> str:
    for sid in MANDATORY_STATUS:
        st = statuses.get(sid)
        if st is None or not st.permits:
            return f"{sid} {st.describe() if st else 'missing'}"
    return ""


def status_lost(statuses: dict) -> bool:
    return bool(status_reason(statuses))
