"""Manual tab: handwheels, jog mode, overrides, cycle, homing, spindle, MDI,
touch-off and measuring-device status.

Rebuilt for the fixed 7I73 panel. Kept from the Industry CAM / prototype
Manual tab: splitter-free sectioned layout, 44 px touch targets, MDI history,
work/machine coordinates, unit handling through UnitState. Dropped: on-screen
hold-to-jog buttons and arrow-key jogging (motion comes from the three
physical wheels; the lathe removed on-screen jog buttons at ff97050), compound
slide, lathe MPG mux, diameter mode.

The tab only reads snapshots and sends commands. It never computes motion
from wheel counts: in offline mode the mock does that, in SIM/LIVE HAL does.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QButtonGroup, QCompleter, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget,
)

from gui.colors import COLORS
from gui.components.widgets import (
    Chip, Lamp, LengthEntry, Section, big_button, caption, value_label,
)
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.interface import OperatingMode
from machine.interface import (
    AXIS_LETTERS, CommandResult, CommandStatus, MachineBackend, MachineSnapshot, OperatingMode,
    absent_panel_limit_reason, home_block_reason, link_block_reason, manual_block_reason, override_limits_block_reason,
    mdi_block_reason, touch_off_block_reason,
)
from machine.jog import KNOB_DETENTS, JogMode, per_count_travel_in


class ManualTab(QWidget):
    message = pyqtSignal(str, str)     # text, level

    def __init__(self, backend: MachineBackend, units: UnitState,
                 sim_panel: Optional[QWidget] = None,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._snap: Optional[MachineSnapshot] = None
        self._wheel_origin = [None] * 3

        root = QHBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        col1 = QVBoxLayout()
        col1.addWidget(self._build_wheels())
        col1.addWidget(self._build_overrides())
        col1.addStretch(1)
        col2 = QVBoxLayout()
        col2.addWidget(self._build_cycle())
        col2.addWidget(self._build_homing_spindle())
        col2.addWidget(self._build_touch_off())
        col2.addStretch(1)
        col3 = QVBoxLayout()
        col3.addWidget(self._build_mdi(), 1)
        col3.addWidget(self._build_measuring())
        for c, stretch in ((col1, 4), (col2, 3), (col3, 3)):
            w = QWidget()
            w.setLayout(c)
            root.addWidget(w, stretch)
        if sim_panel is not None:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(sim_panel)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            scroll.setMinimumWidth(sim_panel.minimumSizeHint().width() + 24)
            scroll.setMaximumWidth(sim_panel.minimumSizeHint().width() + 24)
            root.addWidget(scroll, 0)
        units.changed.connect(lambda _u: self._snap and self.update_snapshot(self._snap))

    # ------------------------------------------------------------------ UI
    def _build_wheels(self) -> QWidget:
        sec = Section("Handwheels  (P00 X • P01 Y • P02 Z)")
        mode_row = QHBoxLayout()
        mode_row.addWidget(caption("Jog mode"))
        self.btn_incr = big_button("Incremental", checkable=True)
        self.btn_vel = big_button("Velocity", checkable=True)
        grp = QButtonGroup(self)
        grp.setExclusive(True)
        for b in (self.btn_incr, self.btn_vel):
            grp.addButton(b)
            mode_row.addWidget(b)
        self.btn_incr.setChecked(True)
        self.btn_incr.clicked.connect(lambda: self._send(self.backend.set_jog_mode(JogMode.INCREMENTAL)))
        self.btn_vel.clicked.connect(lambda: self._send(self.backend.set_jog_mode(JogMode.VELOCITY)))
        self.chip_pending = Chip("", "idle")
        self.chip_pending.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        mode_row.addWidget(self.chip_pending, 1)
        sec.body.addLayout(mode_row)

        knob_row = QHBoxLayout()
        knob_row.addWidget(caption("Knob (P06)"))
        self.knob_lamps = {}
        for d in KNOB_DETENTS:
            lamp = Lamp(str(d.id))
            lamp.setMinimumWidth(44)
            self.knob_lamps[d.id] = lamp
            knob_row.addWidget(lamp)
        knob_row.addStretch(1)
        sec.body.addLayout(knob_row)
        self.lbl_per_count = value_label("", 14)
        self.lbl_per_count.setObjectName("perCount")
        self.lbl_per_count.setWordWrap(True)
        self.lbl_per_count.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sec.body.addWidget(self.lbl_per_count)

        grid = QGridLayout()
        grid.addWidget(caption("Axis"), 0, 0)
        grid.addWidget(caption("Counts since enable"), 0, 1)
        grid.addWidget(caption("Velocity"), 0, 2)
        grid.addWidget(caption("State"), 0, 3)
        self.wheel_counts, self.wheel_vel, self.wheel_state = [], [], []
        for i, letter in enumerate(AXIS_LETTERS):
            name = QLabel(letter)
            name.setStyleSheet(f"color: {COLORS['tab_active']}; font-weight: bold; font-size: 14pt;")
            c = value_label("0", 13)
            v = value_label("", 11)
            st = Chip("", "idle")
            grid.addWidget(name, i + 1, 0)
            grid.addWidget(c, i + 1, 1)
            grid.addWidget(v, i + 1, 2)
            grid.addWidget(st, i + 1, 3)
            self.wheel_counts.append(c)
            self.wheel_vel.append(v)
            self.wheel_state.append(st)
        sec.body.addLayout(grid)
        self.lbl_jog_block = caption("")
        self.lbl_jog_block.setWordWrap(True)
        sec.body.addWidget(self.lbl_jog_block)
        return sec

    def _build_overrides(self) -> QWidget:
        sec = Section("Overrides  (P03 feed • P04 spindle • P05 rapid)")
        grid = QGridLayout()
        for col, text in enumerate(("", "Requested", "Applied", "")):
            grid.addWidget(caption(text), 0, col)
        self.ovr = {}
        for row, (key, label) in enumerate((("feed", "Feed"), ("spindle", "Spindle"),
                                            ("rapid", "Rapid")), 1):
            req, app, chip = value_label("", 13), value_label("", 13), Chip("", "idle")
            grid.addWidget(caption(label), row, 0)
            grid.addWidget(req, row, 1)
            grid.addWidget(app, row, 2)
            grid.addWidget(chip, row, 3)
            self.ovr[key] = (req, app, chip)
        sec.body.addLayout(grid)
        note = caption("Ranges are simulated until ergonomic and spindle tests.")
        note.setWordWrap(True)
        sec.body.addWidget(note)
        return sec

    def _build_cycle(self) -> QWidget:
        sec = Section("Cycle  (I10 Start • I11 Pause)")
        row = QHBoxLayout()
        self.lamp_start = Lamp("START ?")
        self.lamp_pause = Lamp("PAUSE ?")
        row.addWidget(self.lamp_start)
        row.addWidget(self.lamp_pause)
        self.chip_prog = Chip("", "idle")
        row.addWidget(self.chip_prog, 1)
        sec.body.addLayout(row)
        self.lbl_program = caption("No program loaded")
        self.lbl_program.setWordWrap(True)
        self.lbl_program.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sec.body.addWidget(self.lbl_program)
        self.lbl_start_gate = caption("")
        self.lbl_start_gate.setObjectName("startGate")
        self.lbl_start_gate.setWordWrap(True)
        sec.body.addWidget(self.lbl_start_gate)
        row2 = QHBoxLayout()
        self.btn_single = big_button("Single Block", checkable=True)
        self.btn_single.clicked.connect(lambda on: self._send(self.backend.set_single_block(on)))
        self.btn_abort = big_button("Abort", "btn_danger")
        self.btn_abort.clicked.connect(lambda: self._send(self.backend.abort()))
        row2.addWidget(self.btn_single)
        row2.addWidget(self.btn_abort)
        sec.body.addLayout(row2)
        hint = caption("Start and Pause are panel buttons. Start in idle asks the GUI to "
                       "validate a run from line one. Pause holds and never resumes.")
        hint.setWordWrap(True)
        sec.body.addWidget(hint)
        return sec

    def _build_homing_spindle(self) -> QWidget:
        sec = Section("Homing and spindle")
        row = QHBoxLayout()
        self.btn_home = big_button("Home All")
        self.btn_home.clicked.connect(lambda: self._send(self.backend.home_all()))
        row.addWidget(self.btn_home)
        self.homed_chips = []
        for letter in AXIS_LETTERS:
            c = Chip(letter, "warn")
            self.homed_chips.append(c)
            row.addWidget(c)
        self.btn_override = big_button("Override Limits")
        self.btn_override.clicked.connect(lambda: self._send(self.backend.override_limits()))
        row.addWidget(self.btn_override)
        sec.body.addLayout(row)
        self.lbl_limits = caption("")
        self.lbl_limits.setWordWrap(True)
        sec.body.addWidget(self.lbl_limits)
        srow = QHBoxLayout()
        self.spin_rpm = QSpinBox()
        self.spin_rpm.setRange(6000, 24000)
        self.spin_rpm.setSingleStep(500)
        self.spin_rpm.setValue(12000)
        self.spin_rpm.setSuffix(" rpm")
        srow.addWidget(self.spin_rpm)
        for text, d, color in (("FWD", 1, "btn_primary"),
                               ("Stop", 0, "btn_danger")):
            b = big_button(text, color)
            b.clicked.connect(lambda _=False, d=d: self._send(
                self.backend.spindle(d, float(self.spin_rpm.value()))))
            if d:
                self.btn_forward = b
                b.setEnabled(False)
            else:
                self.btn_spindle_stop = b
            srow.addWidget(b)
        sec.body.addLayout(srow)
        return sec

    @staticmethod
    def _touch_context(s, axis):
        offsets = s.offsets
        return (s.active_wcs, offsets.active_index, offsets.wcs[offsets.active_index][axis],
                offsets.g92[axis], s.tool, offsets.tool_length_in, s.axes[axis].machine_in)

    def _touch_off(self, axis):
        current = self.backend.snapshot
        shown = self._snap
        if (shown is None or touch_off_block_reason(shown) or link_block_reason(current)
                or self._touch_context(shown, axis) != self._touch_context(current, axis)):
            return self._send(self.backend._finish(
                "touch_off", AXIS_LETTERS[axis], CommandStatus.REJECTED,
                "Review the refreshed position and work system before touching off"))
        return self._send(self.backend.touch_off(axis, self.touch_entries[axis].value_in()))

    def _build_touch_off(self) -> QWidget:
        sec = Section("Work offset touch-off (active WCS)")
        grid = QGridLayout()
        self.touch_entries = []
        self.touch_buttons = []
        for i, letter in enumerate(AXIS_LETTERS):
            lab = QLabel(letter)
            lab.setStyleSheet(f"color: {COLORS['tab_active']}; font-weight: bold;")
            entry = LengthEntry(self.units, 0.0)
            btn = big_button(f"Set {letter}")
            btn.clicked.connect(lambda _=False, i=i: self._touch_off(i))
            grid.addWidget(lab, i, 0)
            grid.addWidget(entry, i, 1)
            grid.addWidget(btn, i, 2)
            self.touch_entries.append(entry)
            self.touch_buttons.append(btn)
        sec.body.addLayout(grid)
        return sec

    def _build_mdi(self) -> QWidget:
        sec = Section("MDI")
        self.mdi_history = QListWidget()
        self.mdi_history.itemDoubleClicked.connect(lambda it: self.mdi_line.setText(it.text()))
        sec.body.addWidget(self.mdi_history, 1)
        row = QHBoxLayout()
        self.mdi_line = QLineEdit()
        self.mdi_line.setPlaceholderText("e.g. G0 X1 Y1   (literal, sent unchanged)")
        self.mdi_line.returnPressed.connect(self._send_mdi)
        self.btn_send = btn = big_button("Send")
        btn.setEnabled(False)
        btn.clicked.connect(self._send_mdi)
        row.addWidget(self.mdi_line, 1)
        row.addWidget(btn)
        sec.body.addLayout(row)
        note = caption("MDI text is literal: it follows the interpreter's G20/G21, "
                       "not the display selector.")
        note.setWordWrap(True)
        sec.body.addWidget(note)
        return sec

    def _build_measuring(self) -> QWidget:
        sec = Section("Probing and tool height  (I12 • I13)")
        self.probe_rows = {}
        for sid, label, kind in (("I12", "Work probe", "work"), ("I13", "Tool setter", "tool")):
            row = QHBoxLayout()
            row.addWidget(caption(label))
            chip = Chip("", "idle")
            row.addWidget(chip, 1)
            sec.body.addLayout(row)
            self.probe_rows[sid] = chip
        note = caption("Optional. Probing cycles are on the Probing tab (SIM only until "
                       "PR1-PR5). Manual touch-off stays available without either device.")
        note.setWordWrap(True)
        sec.body.addWidget(note)
        return sec

    # --------------------------------------------------------------- actions
    def _send(self, r: CommandResult) -> CommandResult:
        if r.ok:
            self.message.emit(f"{r.command}: accepted ({r.request_id})", "ok")
        else:
            self.message.emit(f"{r.command}: {r.status.value} - {r.reason} ({r.request_id})",
                              "error")
        return r

    def _send_mdi(self) -> None:
        text = self.mdi_line.text().strip()
        if not text:
            return
        # Return in the editable draft must respect the same gate as Send.
        if not self.btn_send.isEnabled():
            self.message.emit(self.btn_send.toolTip() or "MDI unavailable", "error")
            return
        r = self._send(self.backend.mdi(text))
        if r.ok:
            self.mdi_history.addItem(text)
            self.mdi_line.clear()
            self.mdi_line.setCompleter(QCompleter(
                [self.mdi_history.item(i).text() for i in range(self.mdi_history.count())]))

    # ---------------------------------------------------------------- update
    def update_snapshot(self, s: MachineSnapshot) -> None:
        previous = self._snap
        self._snap = s
        why_touch = touch_off_block_reason(s)
        for axis, b in enumerate(self.touch_buttons):
            if b.isDown() and (why_touch or previous is None or
                               self._touch_context(previous, axis) != self._touch_context(s, axis)):
                b.setDown(False)
            b.setEnabled(not why_touch)
            b.setToolTip(why_touch)
        u = self.units
        p = s.panel
        block = manual_block_reason(s)
        self.btn_forward.setEnabled(not block)
        self.btn_forward.setToolTip(block)
        why_mdi = mdi_block_reason(s)
        self.btn_send.setEnabled(not why_mdi)
        self.btn_send.setToolTip(why_mdi)
        self.mdi_line.setToolTip(why_mdi)
        unavailable = link_block_reason(s)
        for button in (self.btn_single, self.btn_incr, self.btn_vel):
            button.setEnabled(not unavailable)
            button.setToolTip(unavailable)
        # Jog mode and knob. Cabinet buttons and fixed overrides remain available.
        absent = p.knob_state == "absent"
        pins = {pin.name for pin in s.hal_pins if pin.bound and pin.value is not None}
        selector_unknown = (s.mode is not OperatingMode.OFFLINE and not absent
                            and not unavailable and "jog-select" not in pins)
        if absent:
            for button in (self.btn_incr, self.btn_vel):
                button.setEnabled(False)
                button.setToolTip("7I73 panel not fitted")
        travel = None
        if unavailable or absent or selector_unknown:
            group = self.btn_incr.group()
            group.setExclusive(False)
            self.btn_incr.setChecked(False)
            self.btn_vel.setChecked(False)
            group.setExclusive(True)
            self.chip_pending.set("unavailable", "warn")
            for lamp in self.knob_lamps.values():
                lamp.set(False, "btn_primary")
            self.lbl_per_count.setText("Wheel scale unavailable" if unavailable or selector_unknown else
                                       "7I73 not fitted. Fixed overrides.")
        else:
            self.btn_incr.setChecked(p.jog_mode is JogMode.INCREMENTAL)
            self.btn_vel.setChecked(p.jog_mode is JogMode.VELOCITY)
            if p.pending_jog_mode is not None:
                self.chip_pending.set(f"{p.pending_jog_mode.value} pending: axes moving", "warn")
            else:
                self.chip_pending.set("applied at rest", "idle")
            for did, lamp in self.knob_lamps.items():
                lamp.set(p.knob_detent == did, "btn_primary")
            travel = per_count_travel_in(p.knob_detent, p.jog_mode)
            if travel is None:
                why = {"settling": "settling",
                       "reserved": "on an unassigned position (5 or 6)"}.get(
                    p.knob_state, "invalid (open or two contacts)")
                self.lbl_per_count.setText(f"knob {why}: wheels inhibited")
            elif p.jog_mode is JogMode.INCREMENTAL:
                self.lbl_per_count.setText(f"{u.increment(travel)} per count")
            else:
                self.lbl_per_count.setText(f"{u.increment(travel)} per count, stops with wheel")
        # Count only between observed eligible samples, independently per wheel.
        why = (unavailable or block or ("7I73 not fitted" if absent else "")
               or ("panel disconnected" if not p.connected else "")
               or p.jog_block_reason or ("invalid selector" if travel is None else ""))
        enable_unknown = (s.mode is not OperatingMode.OFFLINE and not absent
                          and not unavailable and "jog-enable" not in pins)
        missing = []
        for i, axis in enumerate("xyz"):
            unknown = s.mode is not OperatingMode.OFFLINE and "mpg-" + axis not in pins
            if unavailable or absent or not p.connected or enable_unknown or selector_unknown or unknown:
                self._wheel_origin[i] = None
                self.wheel_counts[i].setText("--")
                self.wheel_vel[i].setText("--")
                if enable_unknown or selector_unknown or (unknown and not why):
                    missing.append(axis.upper())
                    self.wheel_state[i].set("unknown", "warn")
                else:
                    self.wheel_state[i].set("locked", "idle")
                continue
            if why or self._wheel_origin[i] is None:
                self._wheel_origin[i] = None if why else p.wheel_counts[i]
            n = 0 if why else p.wheel_counts[i] - self._wheel_origin[i]
            self.wheel_counts[i].setText(f"{n:+d}")
            ax = s.axes[i]
            self.wheel_vel[i].setText(f"{u.feed(abs(ax.velocity_in_s) * 60)}")
            if why:
                self.wheel_state[i].set("locked", "idle")
            elif ax.moving:
                self.wheel_state[i].set("moving", "ok")
            else:
                self.wheel_state[i].set("ready", "info")
        if enable_unknown:
            self.lbl_jog_block.setText("Wheel enable unknown: HAL jog-enable unavailable")
        elif selector_unknown:
            self.lbl_jog_block.setText("Wheel status unknown: selector unavailable")
        elif why:
            self.lbl_jog_block.setText(f"Wheels locked: {why}")
        elif missing:
            self.lbl_jog_block.setText(f"Wheel counts unavailable: {', '.join(missing)}")
        else:
            self.lbl_jog_block.setText("Wheels active. Counts turned while locked are discarded.")
        # Overrides.
        for key, ch in (("feed", p.feed), ("spindle", p.spindle), ("rapid", p.rapid)):
            req, app, chip = self.ovr[key]
            if unavailable:
                req.setText("--")
                app.setText("--")
                chip.set("unavailable", "warn")
                continue
            req.setText("--" if ch.requested is None else f"{ch.requested * 100:5.0f} %")
            app.setText("--" if ch.applied is None else f"{ch.applied * 100:5.0f} %")
            if key == "rapid" and p.rapid_state == "settling":
                chip.set("settling: holding last", "warn")
            elif key == "rapid" and p.rapid_state == "reserved":
                chip.set("unassigned position: Start blocked", "error")
            elif ch.applied is None:
                chip.set("applied unavailable", "warn")
            elif ch.stale:
                chip.set("stale", "warn")
            elif not ch.valid:
                chip.set("invalid: holding last", "error")
            else:
                chip.set("ok", "ok")
        # Cycle.
        # Cabinet contacts are independent of the optional 7I73 panel.
        for lamp, label, pin, pressed, color in (
                (self.lamp_start, "START", "cycle-start", p.start_pressed, "status_ok"),
                (self.lamp_pause, "PAUSE", "cycle-pause", p.pause_pressed, "status_warning")):
            readable = not unavailable and (s.mode is OperatingMode.OFFLINE or any(
                sample.name == pin and sample.bound and sample.value is not None
                for sample in s.hal_pins))
            state = ("pressed" if pressed else "released") if readable else "unavailable"
            lamp.setText(label if readable else label + " ?")
            lamp.setToolTip(f"{pin} {state}")
            lamp.setAccessibleName(f"{label} {state}")
            lamp.set(readable and pressed, color)
        level = {ProgramState.RUNNING: "ok", ProgramState.PAUSED: "warn",
                 ProgramState.STEP_WAIT: "info", ProgramState.FAULTED: "error"}
        if unavailable:
            self.chip_prog.set("UNKNOWN", "warn")
            self.lbl_program.setText(f"Program unavailable ({unavailable})")
        else:
            self.chip_prog.set(s.program_state.value.replace("_", " ").upper(),
                               level.get(s.program_state, "idle"))
            if s.program_file:
                self.lbl_program.setText(f"{s.program_file}  •  line {s.program_line}")
            else:
                self.lbl_program.setText("No program loaded (Edit tab → Load to controller)")
        self.btn_single.setChecked(not unavailable and s.single_block)
        # Homing.
        for chip, ax, letter in zip(self.homed_chips, s.axes, AXIS_LETTERS):
            if unavailable:
                chip.set(f"{letter} ?", "warn")
            elif ax.on_limit:
                chip.set(f"{letter} LIMIT", "error")
            else:
                chip.set(letter, "ok" if ax.homed else "warn")
        home_why = home_block_reason(s)
        self.btn_home.setEnabled(not home_why)
        self.btn_home.setToolTip(home_why)
        self.btn_override.setEnabled(not override_limits_block_reason(s))
        made = [l for l, a in zip(AXIS_LETTERS, s.axes) if a.on_limit]
        if unavailable:
            self.lbl_limits.setText(f"Limit and home status unavailable ({unavailable}).")
        elif reason := absent_panel_limit_reason(s):
            self.lbl_limits.setText(reason)
        elif made:
            self.lbl_limits.setText(
                f"{'/'.join(made)} limit switch made. "
                + ("Limits overridden: Machine On, jog off the switch with the wheel, "
                   "then Home All." if s.limits_overridden else
                   "Press Override Limits, then Machine On and jog off the switch "
                   "with the wheel. Then Home All."))
        else:
            self.lbl_limits.setText("Homing finds each axis's limit switch (shared "
                                    "home/limit input, OEM manual).")
        # Measuring devices.
        for sid, chip in self.probe_rows.items():
            pr = s.probes.get(sid)
            if unavailable or (pr is not None and pr.present and pr.active is None):
                chip.set("unavailable", "warn")
            elif pr is None or not pr.present:
                chip.set("not installed", "idle")
            elif pr.active:
                chip.set("contact", "warn")
            else:
                chip.set("ready, no contact", "info")

    def set_start_gate_text(self, text: str, level: str = "idle") -> None:
        color = {"error": COLORS["status_warning"], "ok": COLORS["status_ok"]}.get(
            level, COLORS["text_secondary"])
        self.lbl_start_gate.setStyleSheet(f"color: {color};")
        self.lbl_start_gate.setText(text)
