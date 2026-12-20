"""Top-of-window ribbon: operating-mode banner, power, state, DRO, units.

Follows the Industry CAM StatusBar layout (power buttons left, DRO centre,
readouts right) in a lighter rebuild for XYZ. The mode banner is persistent
and cannot be hidden: OFFLINE MOCK, LINUXCNC SIM or LIVE MACHINE.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from gui.colors import COLORS, FONTS
from gui.components.widgets import MONO, Chip, StatusDot, big_button, caption
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.interface import (
    AXIS_LETTERS, Freshness, MachineSnapshot, OperatingMode, PowerState,
)
from machine.units import DisplayUnits

BANNER = {
    OperatingMode.OFFLINE: ("OFFLINE MOCK  •  simulated machine and panel  •  "
                            "no LinuxCNC, no outputs", "purple_dark"),
    OperatingMode.SIM: ("LINUXCNC SIMULATION  •  simulation profile only  •  "
                        "no Mesa hardware", "status_info"),
    OperatingMode.LIVE: ("LIVE MACHINE  •  commands move real axes", "status_error"),
}


class ModeBanner(QLabel):
    def __init__(self, mode: OperatingMode, parent: Optional[QWidget] = None) -> None:
        text, color = BANNER[mode]
        super().__init__(text, parent)
        self.mode = mode
        self.setObjectName("modeBanner")
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(30)
        self.setStyleSheet(f"QLabel {{ background: {COLORS[color]}; color: {COLORS['text_primary']};"
                           f" font-weight: bold; letter-spacing: 1px; }}")


class StatusRibbon(QWidget):
    estop_clicked = pyqtSignal()
    reset_clicked = pyqtSignal()
    power_clicked = pyqtSignal(bool)
    work_coords_toggled = pyqtSignal(bool)

    def __init__(self, mode: OperatingMode, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._units = units
        self._snap: Optional[MachineSnapshot] = None
        self._last_axes = None
        self.show_work = True
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.banner = ModeBanner(mode)
        outer.addWidget(self.banner)

        # Lathe controller header (Jacob 2026-12-20): name, power and state on
        # the left, link and the machine buttons (Reset, power, E-STOP) at the
        # top right; the readouts get their own row below.
        head = QWidget()
        head.setObjectName("ribbonHead")
        head.setStyleSheet(f"QWidget#ribbonHead {{ background: {COLORS['bg_status_bar']}; }}")
        top = QHBoxLayout(head)
        top.setContentsMargins(10, 6, 8, 4)
        top.setSpacing(6)
        outer.addWidget(head)
        brand = QLabel("INDUSTRY  /  MILL")
        brand.setObjectName("ribbonBrand")
        brand.setStyleSheet(f"color: {COLORS['accent']}; font-weight: bold;"
                            f" font-size: {FONTS['ui_size'] + 2}pt; letter-spacing: 1px;")
        top.addWidget(brand)
        top.addSpacing(12)

        bar = QWidget()
        bar.setObjectName("ribbonBar")
        bar.setStyleSheet(f"QWidget#ribbonBar {{ background: {COLORS['bg_status_bar']};"
                          f" border-bottom: 1px solid {COLORS['border_normal']}; }}")
        row = QHBoxLayout(bar)
        row.setContentsMargins(10, 2, 8, 6)
        # Width budget: the ribbon sets the window's minimum width and must fit
        # 1920 px with worst-case readouts and the mill PC's fonts (Debian Qt
        # 5.15.15 + Inter 4.1 measured 25 px over, 2026-12-18). Readouts stack
        # in columns rather than sit side by side; test_ribbon_width guards it.
        row.setSpacing(6)
        outer.addWidget(bar)

        self.btn_estop = big_button("E-STOP", "btn_danger")
        self.btn_estop.setMinimumWidth(110)
        self.btn_reset = big_button("Reset")
        self.btn_power = big_button("Machine On", checkable=True)
        self.btn_power.setMinimumWidth(130)
        self.btn_estop.clicked.connect(self.estop_clicked)
        self.btn_reset.clicked.connect(self.reset_clicked)
        self.btn_power.clicked.connect(lambda on: self.power_clicked.emit(on))

        self.chip_power = Chip("E-STOP", "error")
        self.chip_state = Chip("NOT READY", "idle")
        for chip in (self.chip_power, self.chip_state):
            chip.setMinimumWidth(96)
            top.addWidget(chip)

        # DRO
        self.dro = {}
        self.drive_dots = {}      # handwheel drive state per axis (from the Manual tab)
        self.dro_caption = caption("WORK")
        self.dro_caption.setAlignment(Qt.AlignCenter)
        self.dro_caption.setMinimumWidth(70)
        row.addWidget(self.dro_caption)
        # Display choice sits in the header, as the lathe's Display button.
        self.btn_coords = big_button("Work / Machine")
        self.btn_coords.clicked.connect(self._toggle_coords)
        for letter in AXIS_LETTERS:
            box = QVBoxLayout()
            name = QLabel(letter)
            name.setStyleSheet(f"color: {COLORS['tab_active']}; font-weight: bold;")
            val = QLabel("+0.0000")
            val.setObjectName(f"dro{letter}")
            val.setMinimumWidth(150)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            val.setStyleSheet(f"color: {COLORS['text_primary']}; font-family: {MONO};"
                              f" font-size: {FONTS['dro_size']}pt; font-weight: bold;")
            dot = StatusDot(size=12)
            dot.setObjectName(f"drive{letter}")
            self.drive_dots[letter] = dot
            ncol = QVBoxLayout()
            ncol.addWidget(name, 0, Qt.AlignHCenter)
            ncol.addWidget(dot, 0, Qt.AlignHCenter)
            h = QHBoxLayout()
            h.addLayout(ncol)
            h.addWidget(val)
            box.addLayout(h)
            self.dro[letter] = val
            row.addLayout(box)

        # Units selector (always visible) and program units (separate).
        urow = QHBoxLayout()
        self.btn_in = big_button("IN", checkable=True)
        self.btn_mm = big_button("MM", checkable=True)
        for b in (self.btn_in, self.btn_mm):
            b.setMinimumWidth(56)
            urow.addWidget(b)
        grp = QButtonGroup(self)
        grp.setExclusive(True)
        grp.addButton(self.btn_in)
        grp.addButton(self.btn_mm)
        self.btn_in.setChecked(True)
        self.btn_in.clicked.connect(lambda: units.set_units(DisplayUnits.INCH))
        self.btn_mm.clicked.connect(lambda: units.set_units(DisplayUnits.MM))
        # Captions sit beside their controls (lathe density, one short row).
        row.addSpacing(8)
        row.addWidget(caption("Display"))
        row.addLayout(urow)
        row.addSpacing(8)
        row.addWidget(caption("Program"))
        self.chip_gunits = Chip("G20", "idle")
        self.chip_gunits.setToolTip("Interpreter units (G20/G21). Independent of the display selector.")
        row.addWidget(self.chip_gunits, 0, Qt.AlignVCenter)
        row.addSpacing(8)
        # Active work offset and spindle speed, always in view (Jacob, 2026-12-16).
        wcol = QVBoxLayout()
        whead = QHBoxLayout()
        whead.addWidget(caption("Work offset"))
        # A plain readout, not a button-like chip, plus the offset itself
        # (Jacob 2026-12-16: active work offset clearly on the ribbon).
        self.chip_wcs = QLabel("--")
        self.chip_wcs.setObjectName("activeWcs")
        self.chip_wcs.setToolTip("Active work coordinate system (G54-G59.3)")
        self.chip_wcs.setStyleSheet(f"color: {COLORS['tab_active']}; font-family: {MONO};"
                                    f" font-size: 18pt; font-weight: bold;")
        whead.addWidget(self.chip_wcs)
        whead.addStretch(1)
        wcol.addLayout(whead)
        self.lbl_wcs_values = QLabel("")
        self.lbl_wcs_values.setToolTip("Active work offset from machine zero")
        self.lbl_wcs_values.setStyleSheet(f"color: {COLORS['text_secondary']}; font-family: {MONO};"
                                          f" font-size: 9pt;")
        wcol.addWidget(self.lbl_wcs_values)
        wcol.addStretch(1)
        row.addLayout(wcol)
        row.addSpacing(10)
        scol = QVBoxLayout()
        shead = QHBoxLayout()
        shead.addWidget(caption("Spindle (commanded)"))
        self.lbl_spindle = QLabel("--")
        self.lbl_spindle.setMinimumWidth(170)
        self.lbl_spindle.setToolTip("Commanded speed and direction. Actual speed is not "
                                    "measured on this machine.")
        self.lbl_spindle.setStyleSheet(f"color: {COLORS['text_primary']}; font-family: {MONO};"
                                       f" font-size: 16pt; font-weight: bold;")
        shead.addWidget(self.lbl_spindle)
        scol.addLayout(shead)
        row.addLayout(scol)

        # Feed and tool readouts sit under the spindle readout (width budget).
        rcol = scol
        self.lbl_feed = QLabel()
        self.lbl_rpm = QLabel()
        self.lbl_tool = QLabel()
        for lab in (self.lbl_feed, self.lbl_rpm, self.lbl_tool):
            lab.setStyleSheet(f"color: {COLORS['text_primary']}; font-family: {MONO};")
            rcol.addWidget(lab)
        self.lbl_rpm.hide()          # the larger Spindle readout replaces it
        row.addStretch(1)
        top.addStretch(1)
        self.chip_link = Chip("LINK", "idle")
        self.lbl_seq = caption("seq 0")
        top.addWidget(self.btn_coords)
        top.addSpacing(12)
        top.addWidget(self.lbl_seq)
        top.addWidget(self.chip_link)
        top.addSpacing(12)
        for b in (self.btn_reset, self.btn_power, self.btn_estop):
            top.addWidget(b)

        units.changed.connect(self._on_units)

    def _toggle_coords(self) -> None:
        self.show_work = not self.show_work
        self.dro_caption.setText("WORK" if self.show_work else "MACHINE")   # until next update
        self.work_coords_toggled.emit(self.show_work)
        if self._snap:
            self.update_snapshot(self._snap)

    def _on_units(self, units) -> None:
        self.btn_in.setChecked(units is DisplayUnits.INCH)
        self.btn_mm.setChecked(units is DisplayUnits.MM)
        if self._snap:
            self.update_snapshot(self._snap)

    def set_drive_states(self, states) -> None:
        """Per-axis handwheel drive state: blue ready, green moving, grey locked,
        red unknown. Hover shows the word."""
        for st in states:
            dot = self.drive_dots[st.letter]
            dot.set(st.state, st.kind)
            dot.setToolTip(f"{st.letter} wheel: {st.state or 'no data'}")

    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._snap = s
        u = self._units
        # A position that is no longer arriving stays visible (the operator needs
        # the last known pose) but is dimmed and labelled, never shown as live.
        old = "" if s.freshness is Freshness.FRESH else s.freshness.value.upper()
        if not s.connected:
            old = "NO LINK"
        if not old:
            self._last_axes = s.axes
        frame = "WORK" if self.show_work else "MACHINE"
        history = "last received" if self._last_axes else "no position"
        self.dro_caption.setText(f"{frame} - {old}, {history}" if old else frame)
        for letter, ax in zip(AXIS_LETTERS, self._last_axes or s.axes):
            v = ax.work_in if self.show_work else ax.machine_in
            self.dro[letter].setText(u.length(v) if self._last_axes else "--")
            color = (COLORS["text_disabled"] if old else
                     COLORS["text_primary"] if ax.homed else COLORS["status_warning"])
            self.dro[letter].setStyleSheet(
                f"color: {color}; font-family: {MONO}; font-size: {FONTS['dro_size']}pt;"
                f" font-weight: bold;")
            self.dro[letter].setToolTip(
                "No position received" if not self._last_axes else
                f"Last received position ({old.lower()})" if old else
                "" if ax.homed else "Not homed")
        power = {PowerState.ESTOP: ("E-STOP", "error"), PowerState.OFF: ("OFF", "warn"),
                 PowerState.ON: ("ON", "ok")}[s.power]
        self.chip_power.set(*(("UNKNOWN", "warn") if old else power))
        self.btn_power.setChecked(s.power is PowerState.ON)
        self.btn_power.setText("Machine Off" if s.power is PowerState.ON else "Machine On")
        level = {ProgramState.RUNNING: "ok", ProgramState.PAUSED: "warn",
                 ProgramState.STEP_WAIT: "info", ProgramState.FAULTED: "error"}
        if old:
            self.chip_state.set("UNKNOWN", "warn")
        else:
            self.chip_state.set(s.program_state.value.replace("_", " ").upper(),
                                level.get(s.program_state, "idle"))
        self.chip_gunits.set("--" if old else s.program_units, "idle")
        # Rates are not kept once data stops: a stale speed reads as current.
        d = {1: "FWD", -1: "REV"}.get(s.spindle_dir, "")
        if old:
            self.lbl_feed.setText("F  --")
            self.lbl_rpm.setText("S     -- rpm cmd")
        else:
            self.lbl_feed.setText(f"F  {u.feed(s.current_feed_in_min)}")
            self.lbl_rpm.setText(f"S  {s.spindle_rpm_cmd:5.0f} rpm cmd {d}")
        self.lbl_tool.setText("T  --" if old else f"T  {s.tool}")
        self.chip_wcs.setText("--" if old else s.active_wcs)
        if old:
            self.lbl_wcs_values.setText("X --\nY --\nZ --")
        else:
            off = s.offsets.wcs[s.offsets.active_index]
            self.lbl_wcs_values.setText("\n".join(
                f"{a} {u.length(v)}" for a, v in zip(AXIS_LETTERS, off)))
        if old:
            self.lbl_spindle.setText("-- rpm")
        else:
            self.lbl_spindle.setText(f"{s.spindle_rpm_cmd:.0f} rpm {d or 'OFF'}"
                                     if s.spindle_dir else "OFF")
        self.chip_link.setToolTip(s.fault_reason)
        if not s.connected:
            self.chip_link.set("NO LINK", "error")
        elif old:
            self.chip_link.set(old, "warn")
        else:
            self.chip_link.set("LINK OK", "ok")
        self.lbl_seq.setText(f"seq {s.sequence}")
