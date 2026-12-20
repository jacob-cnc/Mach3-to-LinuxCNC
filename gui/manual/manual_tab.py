"""Manual tab: operator setup work. Handwheels and jog mode, spindle, touch-off,
MDI, measuring-device status and homing.

Jacob, 2026-12-16: Manual is for interacting with the machine during setup
(jogging, touch-off, edge finding, simple cuts, MDI, faults). Program-runtime
items (cycle lamps, overrides, Single Block, Start result) live on the Run
tab. Homing happens once a session, so it is a small section that folds away
once every axis is homed. Every section can be collapsed from its title.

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

from gui.manual.step_jog import StepJog
from gui.colors import COLORS
from gui.components.widgets import (
    Chip, Lamp, LengthEntry, Section, big_button, caption, value_label,
)
from gui.components.position_view import position_section, travel_limits_in
from gui.manual.compound_section import CompoundSection
from gui.unit_state import UnitState
from machine.interface import OperatingMode
from machine.interface import (
    AXIS_LETTERS, CommandResult, CommandStatus, MachineBackend, MachineSnapshot, OperatingMode,
    absent_panel_limit_reason, home_block_reason, link_block_reason, manual_block_reason, override_limits_block_reason,
    mdi_block_reason, touch_off_block_reason,
)
from machine.jog import KNOB_DETENTS, JogMode, per_count_travel_in

HOMING_BUTTON_PX = 30      # Homing is used once a session: compact (Jacob, 2026-12-16)
MDI_HISTORY_MIN_PX = 140   # MDI history grows into whatever the right column has left


class WheelState:
    """Drive state of one handwheel axis; shown as a dot in the status ribbon."""

    def __init__(self, letter: str) -> None:
        self.letter, self.state, self.kind = letter, "", "idle"

    def set(self, state: str, kind: str = "idle") -> None:
        self.state, self.kind = state, kind


class ManualTab(QWidget):
    message = pyqtSignal(str, str)     # text, level

    def __init__(self, backend: MachineBackend, units: UnitState,
                 sim_panel: Optional[QWidget] = None,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._snap: Optional[MachineSnapshot] = None

        root = QHBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        self._all_homed: Optional[bool] = None
        # R15: wheel counts that change while live but produce no motion.
        self._wheel_last: list = [None] * 3
        self._wheel_input_t: list = [None] * 3
        # Position viewer (M61) is the centre and largest element; the operator
        # controls support it on either side (Jacob, 2026-12-16).
        left = QVBoxLayout()
        left.addWidget(self._build_wheels())
        left.addWidget(self._build_spindle())
        left.addWidget(self._build_touch_off())      # Jacob: M30 where Homing was,
        self.step_jog = StepJog(backend, units)      # Jacob 2026-12-20: until the 7I73
        self.step_jog.message.connect(self.message)
        self.step_jog.set_collapsed(True)            # opens itself when the panel is absent
        self._step_jog_opened = False
        left.addWidget(self.step_jog)
        left.addWidget(self._build_measuring())      # M28 below it
        left.addStretch(1)
        centre = QVBoxLayout()
        self.sec_position, self.position_view = position_section(units, backend)
        centre.addWidget(self.sec_position, 1)
        right = QVBoxLayout()
        # Jacob: compound jog M63 and Homing M26 swapped; M63 expanded by default.
        self.sec_compound = CompoundSection(backend, units, lambda: travel_limits_in(backend),
                                            self.position_view.set_overlay)
        self.sec_compound.message.connect(self.message)
        right.addWidget(self.sec_compound)
        right.addWidget(self._build_mdi(), 1)       # Jacob: MDI fills the room Homing gave up
        right.addWidget(self._build_homing())
        for c, stretch in ((left, 0), (centre, 5), (right, 3)):   # left at its natural width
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
    def _show_jog_mode(self, active, pending) -> None:
        """Active jog mode: solid bright border. A switch requested while axes
        move: dashed amber border on the requested mode until they stop."""
        for mode, b in ((JogMode.INCREMENTAL, self.btn_incr), (JogMode.VELOCITY, self.btn_vel)):
            if mode is pending:
                border, tip = f"3px dashed {COLORS['status_warning']}", "Pending: applies when all axes stop"
            elif mode is active:
                border, tip = f"3px solid {COLORS['text_primary']}", "Active jog mode"
            else:
                border, tip = f"1px solid {COLORS['border_normal']}", ""
            if b.isEnabled():
                b.setToolTip(tip or "Jog mode")
            state = "pending" if mode is pending else "active" if mode is active else ""
            if b.property("jogState") == state:
                continue
            b.setStyleSheet(
                f"QPushButton {{ background-color: {COLORS['btn_primary']}; color: {COLORS['text_primary']};"
                f" border: {border}; border-radius: 4px; padding: 6px 12px; font-weight: bold; }}"
                f"QPushButton:checked {{ background-color: {COLORS['btn_generate']}; }}"
                f"QPushButton:disabled {{ background-color: {COLORS['bg_surface']};"
                f" color: {COLORS['text_disabled']}; }}")
            b.setProperty("jogState", state)

    NO_MOTION_S = 1.0

    def _track_wheel_input(self, i: int, count: int, moving: bool, locked: bool,
                           now: float) -> None:
        last, self._wheel_last[i] = self._wheel_last[i], count
        if locked or moving:
            self._wheel_input_t[i] = None
        elif last is not None and count != last and self._wheel_input_t[i] is None:
            self._wheel_input_t[i] = now

    def stalled_wheels(self, now: float) -> list:
        """Axes whose wheel turned while live with no motion for NO_MOTION_S."""
        return [AXIS_LETTERS[i] for i, t in enumerate(self._wheel_input_t)
                if t is not None and now - t >= self.NO_MOTION_S]

    def _build_wheels(self) -> QWidget:
        sec = self.sec_wheels = Section("Handwheels  (P00 X • P01 Y • P02 Z)", collapsible=True)
        # Left: jog mode, per-count, wheel grid. Right: knob P06 lamps stacked
        # vertically (Jacob 2026-12-16: compact M31, no dead space).
        outer = QHBoxLayout()
        left = QVBoxLayout()
        mode_row = QHBoxLayout()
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
        self._show_jog_mode(None, None)
        left.addLayout(mode_row)
        knob = QVBoxLayout()
        knob.setSpacing(6)
        knob.addWidget(caption("Knob P06"), 0, Qt.AlignHCenter)
        self.knob_lamps = {}
        for d in KNOB_DETENTS:
            lamp = Lamp(str(d.id))
            lamp.setMinimumSize(56, 32)
            lamp.setMaximumHeight(32)
            self.knob_lamps[d.id] = lamp
            knob.addWidget(lamp, 0, Qt.AlignHCenter)
        knob.addStretch(1)
        self.lbl_per_count = value_label("", 12)
        self.lbl_per_count.setObjectName("perCount")
        self.lbl_per_count.setWordWrap(True)
        self.lbl_per_count.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        left.addWidget(self.lbl_per_count)

        # One global jog feed readout; the wheel setting applies to all axes
        # (Jacob 2026-12-16). Per-axis drive state is shown in the ribbon.
        feed_row = QHBoxLayout()
        feed_row.addWidget(caption("Jog feed"))
        self.lbl_jog_feed = value_label("--", 13)
        self.lbl_jog_feed.setObjectName("jogFeed")
        feed_row.addWidget(self.lbl_jog_feed, 1)
        left.addLayout(feed_row)
        self.wheel_state = [WheelState(letter) for letter in AXIS_LETTERS]
        self.lbl_jog_block = caption("")
        self.lbl_jog_block.setWordWrap(True)
        self.lbl_jog_block.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        left.addWidget(self.lbl_jog_block)
        outer.addLayout(left, 1)
        outer.addSpacing(8)
        outer.addLayout(knob)
        sec.body.addLayout(outer)
        return sec

    def _build_homing(self) -> QWidget:
        sec = self.sec_homing = Section("Homing", collapsible=True)
        row = QHBoxLayout()
        self.btn_home = big_button("Home All")
        self.btn_home.clicked.connect(lambda: self._send(self.backend.home_all()))
        row.addWidget(self.btn_home)
        # Jacob: Homing at half height. Compact buttons; the caption shows only
        # when there is something to act on (limit made, status unavailable).
        self.homed_chips = []
        for letter in AXIS_LETTERS:
            c = Chip(letter, "warn")
            self.homed_chips.append(c)
            row.addWidget(c)
        self.btn_override = big_button("Override Limits")
        self.btn_override.clicked.connect(lambda: self._send(self.backend.override_limits()))
        row.addWidget(self.btn_override)
        for b in (self.btn_home, self.btn_override):
            b.setMinimumHeight(0)
            b.setFixedHeight(HOMING_BUTTON_PX)
            b.setStyleSheet(b.styleSheet().replace("padding: 6px 12px;",
                                                    "padding: 2px 10px; min-height: 0px;"))
        sec.body.addLayout(row)
        self.lbl_limits = caption("")
        self.lbl_limits.setWordWrap(True)
        self.lbl_limits.hide()
        sec.body.addWidget(self.lbl_limits)
        return sec

    def _build_spindle(self) -> QWidget:
        sec = self.sec_spindle = Section("Spindle", collapsible=True)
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
        sec = self.sec_touch = Section("Work offset touch-off (active WCS)", collapsible=True)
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
        self.lbl_touch_hint = caption("")
        self.lbl_touch_hint.setWordWrap(True)
        self.lbl_touch_hint.setStyleSheet(f"color: {COLORS['status_warning']};")
        self.lbl_touch_hint.hide()
        sec.body.addWidget(self.lbl_touch_hint)
        return sec

    def _build_mdi(self) -> QWidget:
        sec = self.sec_mdi = Section("MDI", collapsible=True)
        self.mdi_history = QListWidget()
        self.mdi_history.itemDoubleClicked.connect(lambda it: self.mdi_line.setText(it.text()))
        self.mdi_history.setMinimumHeight(MDI_HISTORY_MIN_PX)   # grows to fill the column
        sec.body.addWidget(self.mdi_history)
        row = QHBoxLayout()
        self.mdi_line = QLineEdit()
        self.mdi_line.setPlaceholderText("e.g. G0 X1 Y1   (literal, sent unchanged)")
        self.mdi_line.returnPressed.connect(self._send_mdi)
        self.btn_send = btn = big_button("Send")
        btn.setEnabled(False)
        btn.clicked.connect(self._send_mdi)
        row.addWidget(self.mdi_line, 1)
        row.addWidget(btn)
        self.btn_abort = big_button("Abort", "btn_danger")
        self.btn_abort.setToolTip("Stop MDI, jog or program motion (Esc does the same)")
        self.btn_abort.clicked.connect(lambda: self._send(self.backend.abort()))
        row.addWidget(self.btn_abort)
        sec.body.addLayout(row)
        note = caption("MDI text is literal: it follows the interpreter's G20/G21, "
                       "not the display selector.")
        note.setWordWrap(True)
        sec.body.addWidget(note)
        return sec

    def _build_measuring(self) -> QWidget:
        sec = self.sec_measuring = Section("Probing and tool height  (I12 • I13)",
                                             collapsible=True)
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
        self.position_view.update_snapshot(s)
        self.sec_compound.update_snapshot(s)
        self.step_jog.update_snapshot(s)
        if s.panel.knob_state == "absent" and not self._step_jog_opened:
            self._step_jog_opened = True
            self.step_jog.set_collapsed(False)
        why_touch = touch_off_block_reason(s)
        for axis, b in enumerate(self.touch_buttons):
            if b.isDown() and (why_touch or previous is None or
                               self._touch_context(previous, axis) != self._touch_context(s, axis)):
                b.setDown(False)
            b.setEnabled(not why_touch)
            b.setToolTip(why_touch)
        # Z touch-off with no tool length active is valid but shifts once a tool's
        # length is applied (found in a SIM walkthrough, 2026-12-16).
        no_tlo = not link_block_reason(s) and (s.tool == 0 or not s.offsets.tool_length_in)
        self.lbl_touch_hint.setText(
            f"Set Z now uses no tool length (T{s.tool}). Load the cutting tool first, "
            "or Z work zero shifts by its length." if no_tlo else "")
        self.lbl_touch_hint.setVisible(no_tlo)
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
        for button in (self.btn_incr, self.btn_vel):
            button.setEnabled(not unavailable)
            if unavailable:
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
            self._show_jog_mode(None, None)
            for lamp in self.knob_lamps.values():
                lamp.set(False, "btn_primary")
            self.lbl_per_count.setText("Wheel scale unavailable" if unavailable or selector_unknown else
                                       "7I73 not fitted. Fixed overrides.")
        else:
            self.btn_incr.setChecked(p.jog_mode is JogMode.INCREMENTAL)
            self.btn_vel.setChecked(p.jog_mode is JogMode.VELOCITY)
            self._show_jog_mode(p.jog_mode, p.pending_jog_mode)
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
                if enable_unknown or selector_unknown or (unknown and not why):
                    missing.append(axis.upper())
                    self.wheel_state[i].set("unknown", "warn")
                else:
                    self.wheel_state[i].set("locked", "idle")
                continue
            ax = s.axes[i]
            self._track_wheel_input(i, p.wheel_counts[i], ax.moving, bool(why), s.timestamp)
            if why:
                self.wheel_state[i].set("locked", "idle")
            elif ax.moving:
                self.wheel_state[i].set("moving", "ok")
            else:
                self.wheel_state[i].set("ready", "info")
        live = [st.state for st in self.wheel_state if st.state in ("ready", "moving")]
        if (unavailable or absent or not p.connected or enable_unknown or selector_unknown
                or any(st.state == "unknown" for st in self.wheel_state)):
            self.lbl_jog_feed.setText("--")
        else:
            peak = max((abs(ax.velocity_in_s) for ax in s.axes), default=0.0)
            self.lbl_jog_feed.setText(u.feed(peak * 60) if live else "--")
        if enable_unknown:
            self.lbl_jog_block.setText("Wheel enable unknown: HAL jog-enable unavailable")
        elif selector_unknown:
            self.lbl_jog_block.setText("Wheel status unknown: selector unavailable")
        elif why:
            self.lbl_jog_block.setText(f"Wheels locked: {why}")
        elif missing:
            self.lbl_jog_block.setText(f"Wheel counts unavailable: {', '.join(missing)}")
        elif self.stalled_wheels(s.timestamp):
            # Codex R15 wording: counts and enable alone cannot name the cause.
            self.lbl_jog_block.setText("Wheel input detected, no motion observed ("
                                       + ", ".join(self.stalled_wheels(s.timestamp)) + ")")
        else:
            self.lbl_jog_block.setText("")          # nothing to explain when wheels are live
        self.btn_abort.setEnabled(s.connected)
        # Homing.
        for chip, ax, letter in zip(self.homed_chips, s.axes, AXIS_LETTERS):
            if unavailable:
                chip.set(f"{letter} ?", "warn")
            elif ax.on_limit:
                chip.set(f"{letter} LIMIT", "error")
            else:
                chip.set(letter, "ok" if ax.homed else "warn")
        all_homed = (not unavailable and all(a.homed for a in s.axes)
                     and not any(a.on_limit for a in s.axes))
        if all_homed != self._all_homed:     # fold once homed, unfold when needed
            self.sec_homing.set_collapsed(all_homed)
            self._all_homed = all_homed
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
        info_only = not unavailable and not made and not absent_panel_limit_reason(s)
        self.lbl_limits.setVisible(not info_only)
        self.sec_homing.setToolTip(self.lbl_limits.text() if info_only else "")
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
