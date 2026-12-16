"""Probing tab: Z surface and single X/Y edges with the work probe (I12). SIM only.

The cycle runs inside LinuxCNC (machine/probing.py). This page shows the
devices, the cycle settings, and then the MEASURED surface separately from the
PROPOSED work offset (PROJECT_PLAN PR2). Only Apply writes the offset, and only
while the setup the measurement depends on (tool, tool length, tip diameter,
active system, G92) is the same as when it was taken. Edges use the tip
diameter from the tool table, uncalibrated until PR2's calibration exists. Manual touch-off on the Manual tab
stays available without any device.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from gui.components.widgets import Chip, LengthEntry, Section, big_button, caption, value_label
from gui.unit_state import UnitState
from machine.interface import (
    CommandResult, MachineBackend, MachineSnapshot, OperatingMode, ToolEntry, link_block_reason,
)
from machine.probing import (
    BORE, BOSS, CORNER, CORNERS, CYCLES, OUTSIDE_KINDS, TOOL_SETTER, WORK_PROBE, BoreFit,
    Outside, ProbeSettings, clearance_key, corner_point, cycle_for, fit_bore, fit_boss,
    SETTER_CAL, measured_tool_length, proposed_setter_zero,
    probe_block_reason, proposed_work_offset, tip_diameter,
)


OBSTRUCTION_HELP = (
    "Highest point of stock, fixture or clamps anywhere the probe travels, as tip Z in "
    "the active work system. Clearance Z must be above it. This checks height only, not "
    "side clearance or holder fit.")
OBSTRUCTION_STALE = ("The tool, compensation or work frame changed: enter the highest "
                     "stock, fixture or clamp Z again.")


@dataclass(frozen=True)
class Measurement:
    request_id: str
    kind: str
    axis: int
    trip: float                 # machine position on ``axis`` at contact (tip centre)
    tool: int
    tlo: float
    tip_d: float
    wcs: str
    g5x: float                  # active system's offset on ``axis`` when measured
    g92: float

    @staticmethod
    def key(s: MachineSnapshot, axis: int, tip_d: float) -> tuple:
        return (s.tool, round(s.offsets.tool_length_in, 9), round(tip_d, 9),
                s.active_wcs, round(s.offsets.g92[axis], 9))

    def same_setup(self, s: MachineSnapshot, tip_d: float) -> bool:
        return self.key(s, self.axis, tip_d) == (
            self.tool, round(self.tlo, 9), round(self.tip_d, 9), self.wcs,
            round(self.g92, 9))

    def reading_now(self) -> float:
        """What the touched feature reads in the active system now."""
        if self.axis == 2:
            return self.trip - self.g5x - self.g92 - self.tlo
        c = cycle_for(self.kind)
        return self.trip + c.direction * self.tip_d / 2 - self.g5x - self.g92


@dataclass(frozen=True)
class BoreMeasurement:
    request_id: str
    fit: BoreFit
    tool: int
    tlo: float
    tip_d: float
    wcs: str
    g5x: tuple                  # active system's (X, Y) offset when measured
    g92: tuple                  # (X, Y)
    kind: str = BORE

    def same_setup(self, s: MachineSnapshot, tip_d: float) -> bool:
        return (s.tool, round(s.offsets.tool_length_in, 9), round(tip_d, 9), s.active_wcs,
                round(s.offsets.g92[0], 9), round(s.offsets.g92[1], 9)) == (
            self.tool, round(self.tlo, 9), round(self.tip_d, 9), self.wcs,
            round(self.g92[0], 9), round(self.g92[1], 9))

    def proposed(self, value_in: float) -> tuple:
        """G5x X, Y that make the centre read ``value_in`` on both axes."""
        return tuple(self.fit.centre_work[i] + self.g5x[i] - value_in for i in (0, 1))


_TABLE_CHANGED = "Tool table length changed: measure again"
_OFFSET_CHANGED = "Work offset changed: probe again"


class ProbingTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._snap: Optional[MachineSnapshot] = None
        self._request = ""                  # our cycle's request id
        self._started_kind = "z_down"
        self._tool_request = ""
        self._tool_kind = "tool"            # or SETTER_CAL, for the running request
        self.tool_measurement: Optional[tuple] = None    # (tool, length, table length)
        # R18: (trip Z, proposed SETTER_ZERO_Z, INI value now): a proposal only.
        self.calibration: Optional[tuple] = None
        self.measurement: Optional[Measurement] = None
        from gui.probing.calibration import CalibrationPanel  # noqa: PLC0415
        self.cal = CalibrationPanel(backend, units, self.settings, self.settings_pending)
        self.cal.message.connect(self.message)
        self._build()
        self._on_cycle_changed()
        units.changed.connect(lambda _u: self._render_result())

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(self._build_devices())
        left.addWidget(self._build_settings())
        left.addWidget(self._build_setter())
        left.addStretch(1)
        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._build_cycle())
        right.addWidget(self._build_result())
        right.addWidget(self.cal.section)
        right.addStretch(1)
        for lay, stretch in ((left, 2), (right, 3)):
            w = QWidget()
            w.setLayout(lay)
            root.addWidget(w, stretch)

    def _build_devices(self) -> Section:
        sec = Section("Measuring devices  (optional)")
        grid = QGridLayout()
        self.device_chips = {}
        for r, (sid, name) in enumerate(((WORK_PROBE, "Work probe"),
                                         (TOOL_SETTER, "Tool setter"))):
            grid.addWidget(caption(f"{name} ({sid})"), r, 0)
            chip = Chip("", "idle")
            grid.addWidget(chip, r, 1)
            self.device_chips[sid] = chip
        sec.body.addLayout(grid)
        note = caption("Both devices reach LinuxCNC's single probe input. A cycle "
                       "will not start while either one reads contact. Manual touch-off "
                       "(Manual tab) never needs a device.")
        note.setWordWrap(True)
        sec.body.addWidget(note)
        return sec

    def _build_settings(self) -> Section:
        sec = Section("Cycle settings")
        d = ProbeSettings()
        grid = QGridLayout()
        self.entries = {}
        rows = (("search_in", "Search distance", d.search_in),
                ("fast_in_min", "Fast feed (per minute)", d.fast_in_min),
                ("slow_in_min", "Slow feed (per minute)", d.slow_in_min),
                ("latch_in", "Back-off before the slow pass", d.latch_in),
                ("retract_in", "Retract after contact", d.retract_in))
        for r, (key, label, value) in enumerate(rows):
            grid.addWidget(caption(label), r, 0)
            e = LengthEntry(self.units, value)
            grid.addWidget(e, r, 1)
            self.entries[key] = e
        sec.body.addLayout(grid)
        return sec

    def _build_setter(self) -> Section:
        sec = Section("Tool length  (tool setter I13)")
        self.lbl_setter = caption("")
        self.lbl_setter.setWordWrap(True)
        sec.body.addWidget(self.lbl_setter)
        row = QHBoxLayout()
        self.chip_tool_ready = Chip("", "idle")
        row.addWidget(self.chip_tool_ready, 1)
        self.btn_measure_tool = big_button("Measure tool")
        self.btn_measure_tool.clicked.connect(self.start_tool)
        row.addWidget(self.btn_measure_tool)
        sec.body.addLayout(row)
        grid = QGridLayout()
        self.lbl_tool_measured = value_label("-")
        self.lbl_tool_table = value_label("-")
        self.lbl_tool_change = value_label("-")
        self.tool_caps = []
        for r, (cap, lab) in enumerate((("Measured length", self.lbl_tool_measured),
                                        ("Table length now", self.lbl_tool_table),
                                        ("Change", self.lbl_tool_change))):
            c = caption(cap)
            self.tool_caps.append(c)
            grid.addWidget(c, r, 0)
            grid.addWidget(lab, r, 1)
        sec.body.addLayout(grid)
        row2 = QHBoxLayout()
        self.chip_tool_result = Chip("No measurement yet", "idle")
        row2.addWidget(self.chip_tool_result, 1)
        self.btn_apply_tool = big_button("Apply length")
        self.btn_apply_tool.clicked.connect(self.apply_tool)
        row2.addWidget(self.btn_apply_tool)
        self.btn_copy_ini = big_button("Copy INI line")
        self.btn_copy_ini.clicked.connect(self.copy_ini_line)
        self.btn_copy_ini.setVisible(False)
        row2.addWidget(self.btn_copy_ini)
        sec.body.addLayout(row2)
        return sec

    # ---------------------------------------------------------- tool setter
    def tool_kind(self, s: Optional[MachineSnapshot]) -> str:
        """The reference tool in the spindle calibrates the setter (R18)."""
        ref = self.backend.probe_config().setter_ref_tool
        return SETTER_CAL if s is not None and ref and s.tool == ref else "tool"

    def tool_block_reason(self, s: Optional[MachineSnapshot]) -> str:
        if s is None:
            return "no data"
        if self.settings_pending():
            return "Finish editing probe settings"
        ini = self.backend.controller_files()
        limits = getattr(ini, "limits", ()) or None
        return probe_block_reason(s, self.backend.mode, self.backend.probe_config(),
                                  self.settings(), limits, self.tool_kind(s))

    def start_tool(self) -> Optional[CommandResult]:
        # The button state may predate a pending edit. Check before reading settings.
        why = self.tool_block_reason(self._snap)
        self.tool_measurement = self.calibration = None
        self.btn_apply_tool.setEnabled(False)
        if why:
            self.chip_tool_result.set(f"No measurement: {why}", "error")
            self.message.emit(f"Probe refused: {why}", "error")
            return None
        kind = self.tool_kind(self._snap)
        r = self._send(self.backend.probe_cycle(kind, self.settings()))
        if r.ok:
            self._tool_request = r.request_id
            self._tool_kind = kind
            self.chip_tool_result.set("Measuring...", "info")
        else:
            self.chip_tool_result.set(f"No measurement: {r.reason}", "error")
        return r

    def ini_line(self) -> str:
        c = self.calibration
        return "" if c is None else f"SETTER_ZERO_Z = {c[1]:.4f}"

    def copy_ini_line(self) -> str:
        """The proposal as an INI line on the clipboard. Nothing is written."""
        line = self.ini_line()
        if line:
            from PyQt5.QtWidgets import QApplication  # noqa: PLC0415
            QApplication.clipboard().setText(line)
            self.message.emit(f"Copied '{line}': put it in [PROBE] by hand, then restart",
                              "info")
        return line

    def apply_tool_block_reason(self, s: Optional[MachineSnapshot]) -> str:
        m = self.tool_measurement
        if m is None:
            return "no measurement"
        if s is None or not s.connected:
            return "no link"
        if s.tool != m[0]:
            return f"T{m[0]} is no longer in the spindle: measure again"
        current = next((t.z_offset_in for t in s.tools if t.number == m[0]), None)
        if current != m[2]:
            return _TABLE_CHANGED
        if s.probe_busy or not s.at_rest:
            return "wait for the machine to stop"
        return ""

    def apply_tool(self) -> Optional[CommandResult]:
        s = self._snap
        why = self.apply_tool_block_reason(s)
        if why:
            self.message.emit(f"Apply refused: {why}", "error")
            return None
        n, length, _table = self.tool_measurement
        old = next((t for t in s.tools if t.number == n), ToolEntry(n))
        r = self._send(self.backend.set_tool(ToolEntry(n, length, old.diameter_in,
                                                       old.comment)))
        if r.ok:
            g43 = self._send(self.backend.mdi(f"G43 H{n}"))   # apply it now
            self.chip_tool_result.set(
                f"T{n} length set to {self.units.length(length)} {self.units.suffix}"
                + ("" if g43.ok else ": G43 not re-applied, do it before cutting"),
                "ok" if g43.ok else "warn")
            self.tool_measurement = None
        return r

    def _update_setter(self, s: MachineSnapshot) -> None:
        cfg = self.backend.probe_config()
        if cfg.setter_xy and cfg.setter_zero_z is not None:
            self.lbl_setter.setText(
                f"Setter at X {self.units.length(cfg.setter_xy[0])} Y "
                f"{self.units.length(cfg.setter_xy[1])} (machine). A zero-length tool trips "
                f"at Z {self.units.length(cfg.setter_zero_z)}. The cycle goes to the top of "
                "Z first, then over the setter, measures, and returns to the top. Spindle "
                "off.")
        else:
            self.lbl_setter.setText("Setter position and reference are not configured "
                                    "(INI [PROBE] SETTER_X, SETTER_Y, SETTER_ZERO_Z).")
        res = s.probe_result
        if self._tool_request and res is not None and res.request_id == self._tool_request \
                and not s.probe_busy:
            self._tool_request = ""
            if self._tool_kind == SETTER_CAL:
                if res.ok and len(res.machine_in) == 3:
                    trip = res.machine_in[2]
                    self.calibration = (trip, proposed_setter_zero(trip, cfg),
                                        cfg.setter_zero_z)
                    self.chip_tool_result.set(
                        "Proposal only: review it, set [PROBE] SETTER_ZERO_Z in the INI "
                        "by hand and restart. Nothing was written.", "info")
                else:
                    self.calibration = None
                    self.chip_tool_result.set(f"No calibration: {res.error}", "error")
            elif res.ok and len(res.machine_in) == 3 and cfg.setter_zero_z is not None:
                length = measured_tool_length(res.machine_in[2], cfg)
                table = next((t.z_offset_in for t in s.tools if t.number == s.tool), 0.0)
                self.tool_measurement = (s.tool, length, table)
                self.chip_tool_result.set("Measured: check, then Apply length", "info")
            else:
                self.tool_measurement = None
                self.chip_tool_result.set(f"No measurement: {res.error}", "error")
        busy = s.probe_busy
        why = "probe cycle running" if busy else self.tool_block_reason(s)
        cal = self.tool_kind(s) == SETTER_CAL
        self.btn_measure_tool.setText(f"Calibrate setter (T{s.tool})" if cal else
                                      f"Measure T{s.tool}" if s.tool else "Measure tool")
        self.chip_tool_ready.set("Ready to measure" if not why else why,
                                 "ok" if not why else ("info" if busy else "idle"))
        self.btn_measure_tool.setEnabled(not why)
        apply_reason = self.apply_tool_block_reason(s)
        self.btn_apply_tool.setEnabled(not apply_reason)
        if self.tool_measurement is not None and apply_reason == _TABLE_CHANGED:
            self.tool_measurement = None
            self.chip_tool_result.set(apply_reason, "error")
        m = self.tool_measurement
        u = self.units
        c = self.calibration
        self.btn_copy_ini.setVisible(c is not None)
        self.btn_apply_tool.setVisible(c is None)
        caps = (("Proposed SETTER_ZERO_Z", "INI SETTER_ZERO_Z now", "Change") if c else
                ("Measured length", "Table length now", "Change"))
        for w, text in zip(self.tool_caps, caps):
            w.setText(text)
        if c is not None:
            self.lbl_tool_measured.setText(f"{u.length(c[1])}  (trip Z {u.length(c[0])})")
            self.lbl_tool_table.setText("not set" if c[2] is None else u.length(c[2]))
            self.lbl_tool_change.setText("-" if c[2] is None else u.length(c[1] - c[2]))
        elif m is None:
            for lab in (self.lbl_tool_measured, self.lbl_tool_table, self.lbl_tool_change):
                lab.setText("-")
        else:
            self.lbl_tool_measured.setText(f"T{m[0]}  {u.length(m[1])}")
            self.lbl_tool_table.setText(f"T{m[0]}  {u.length(m[2])}")
            self.lbl_tool_change.setText(u.length(m[1] - m[2]))

    def _build_cycle(self) -> Section:
        sec = Section("Cycle  (work probe in the spindle)")
        row0 = QHBoxLayout()
        row0.addWidget(caption("Measure"))
        self.cmb_cycle = QComboBox()
        for c in CYCLES.values():
            self.cmb_cycle.addItem(c.label, c.key)
        self.cmb_cycle.addItem("Bore centre (inside: +/-X, then +/-Y)", BORE)
        self.cmb_cycle.addItem("Boss centre (outside: +/-X, then +/-Y)", BOSS)
        self.cmb_cycle.addItem("Corner (outside: one X face, one Y face)", CORNER)
        self.cmb_cycle.currentIndexChanged.connect(lambda _i: self._on_cycle_changed())
        row0.addWidget(self.cmb_cycle, 1)
        sec.body.addLayout(row0)
        sec.body.addWidget(self._build_outside())
        row = QHBoxLayout()
        self.lbl_should = caption("Touched surface should read")
        row.addWidget(self.lbl_should)
        self.surface = LengthEntry(self.units, 0.0)
        row.addWidget(self.surface)
        self.lbl_wcs = caption("")
        row.addWidget(self.lbl_wcs, 1)
        sec.body.addLayout(row)
        row2 = QHBoxLayout()
        self.chip_ready = Chip("", "idle")
        row2.addWidget(self.chip_ready, 1)
        self.btn_probe = big_button("Probe")
        self.btn_probe.clicked.connect(self.start_probe)
        row2.addWidget(self.btn_probe)
        sec.body.addLayout(row2)
        how = caption("Fast search, back off, slow measure, retract, along one axis. The "
                      "cycle stops at the first contact and aborts with a message if there "
                      "is none within the search distance. For an edge, start beside the "
                      "part with the tip below its top; the edge is the contact plus the "
                      "tip radius. Nothing is written until you Apply.")
        how.setWordWrap(True)
        sec.body.addWidget(how)
        return sec

    def _build_outside(self) -> QWidget:
        """Boss/corner geometry (Codex clearance rules): tip Z in the active system."""
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        self.lbl_size = caption("Boss size (rough)")
        self.out_size = LengthEntry(self.units, 1.0)
        self.out_margin = LengthEntry(self.units, 0.25)
        self.out_probe_z = LengthEntry(self.units, -0.25)
        self.out_clear_z = LengthEntry(self.units, 0.25)
        self.cmb_corner = QComboBox()
        for label, dirs in CORNERS.items():
            self.cmb_corner.addItem(label, dirs)
        self.lbl_margin = caption("Approach margin")
        self.lbl_corner = caption("Corner")
        # Codex 176cf91: session-only, never pre-filled, cleared on any change of
        # tool, compensation or work frame.
        self.out_obstruction = LengthEntry(self.units, None, optional=True)
        self.out_obstruction.edit.setPlaceholderText("required")
        self._obstruction_key: tuple = ()
        self.out_obstruction.committed.connect(self._obstruction_entered)
        self.out_obstruction.cleared.connect(self._obstruction_entered)
        cells = ((self.lbl_size, self.out_size, self.lbl_margin, self.out_margin),
                 (caption("Probe at Z"), self.out_probe_z, caption("Clearance Z"),
                  self.out_clear_z),
                 (caption("Highest stock/clamp Z"), self.out_obstruction,
                  self.lbl_corner, self.cmb_corner))
        for r, row in enumerate(cells):
            for c, item in enumerate(row):
                if item is not None:
                    g.addWidget(item, r, c)
        self.lbl_obstruction = caption(OBSTRUCTION_HELP)
        self.lbl_obstruction.setWordWrap(True)
        g.addWidget(self.lbl_obstruction, len(cells), 0, 1, 4)
        self.outside_box = w
        return w

    def _obstruction_entered(self, *_a) -> None:
        s = self._snap
        has = self.out_obstruction.value_in() is not None
        self._obstruction_key = clearance_key(s) if (has and s is not None) else ()
        self.lbl_obstruction.setText(OBSTRUCTION_HELP)

    def _expire_obstruction(self, s: MachineSnapshot) -> None:
        pending = self.out_obstruction.edit.isModified()
        if not pending and self.out_obstruction.value_in() is None:
            return
        key = clearance_key(self._snap) if pending and self._snap else self._obstruction_key
        if key != clearance_key(s):
            self.out_obstruction.set_value_in(None)
            self._obstruction_key = ()
            self.lbl_obstruction.setText(OBSTRUCTION_STALE)

    def outside(self) -> Outside:
        for e in (self.out_size, self.out_margin, self.out_probe_z, self.out_clear_z):
            e.resolve_before_unit_change()
        self.out_obstruction.resolve_before_unit_change()
        return Outside(self.out_size.value_in(), self.out_margin.value_in(),
                       self.out_probe_z.value_in(), self.out_clear_z.value_in(),
                       self.cmb_corner.currentData(),
                       obstruction_z_in=self.out_obstruction.value_in(),
                       setup_key=self._obstruction_key)

    def cycle_settings(self) -> ProbeSettings:
        st = self.settings()
        return replace(st, outside=self.outside()) if self.kind in OUTSIDE_KINDS else st

    def _build_result(self) -> Section:
        sec = Section("Result")
        grid = QGridLayout()
        self.lbl_trip = value_label("-")
        self.lbl_now = value_label("-")
        self.lbl_current = value_label("-")
        self.lbl_proposed = value_label("-")
        self.lbl_change = value_label("-")
        self.result_captions = []
        for r, lab in enumerate((self.lbl_trip, self.lbl_now, self.lbl_current,
                                 self.lbl_proposed, self.lbl_change)):
            cap = caption("")
            self.result_captions.append(cap)
            grid.addWidget(cap, r, 0)
            grid.addWidget(lab, r, 1)
        sec.body.addLayout(grid)
        row = QHBoxLayout()
        self.chip_result = Chip("No measurement yet", "idle")
        row.addWidget(self.chip_result, 1)
        self.btn_apply = big_button("Apply")
        self.btn_apply.clicked.connect(self.apply)
        row.addWidget(self.btn_apply)
        sec.body.addLayout(row)
        return sec

    # ------------------------------------------------------------- actions
    def _send(self, r: CommandResult) -> CommandResult:
        if r.ok:
            self.message.emit(f"{r.command}: accepted ({r.request_id})", "ok")
        else:
            self.message.emit(f"{r.command}: {r.status.value} - {r.reason} ({r.request_id})",
                              "error")
        return r

    def settings_pending(self) -> bool:
        return any(e.edit.isModified() for e in self.entries.values())

    def settings(self) -> ProbeSettings:
        for e in self.entries.values():
            e.resolve_before_unit_change()       # take what is typed, unfinished or not
        return ProbeSettings(**{k: e.value_in() for k, e in self.entries.items()})

    @property
    def kind(self) -> str:
        return self.cmb_cycle.currentData()

    def set_cycle(self, kind: str) -> None:
        self.cmb_cycle.setCurrentIndex(self.cmb_cycle.findData(kind))

    def _on_cycle_changed(self) -> None:
        outside = self.kind in OUTSIDE_KINDS
        self.outside_box.setVisible(outside)
        boss = self.kind == BOSS
        self.lbl_size.setText("Boss size (rough)" if boss else "Inset along each face")
        for w in (self.lbl_margin, self.out_margin):
            w.setVisible(boss)
        for w in (self.lbl_corner, self.cmb_corner):
            w.setVisible(self.kind == CORNER)
        if self.kind == BORE:
            self.lbl_should.setText("Bore centre should read (X and Y)")
            self.btn_probe.setText("Probe bore")
        elif boss:
            self.lbl_should.setText("Boss centre should read (X and Y)")
            self.btn_probe.setText("Probe boss")
        elif self.kind == CORNER:
            self.lbl_should.setText("Corner should read (X and Y)")
            self.btn_probe.setText("Probe corner")
        else:
            c = cycle_for(self.kind)
            feature = "surface" if c.axis == 2 else f"{c.letter} edge"
            self.lbl_should.setText(f"Touched {feature} should read")
            self.btn_probe.setText(f"Probe {feature}")
        self._render_result()

    def block_reason(self, s: Optional[MachineSnapshot]) -> str:
        if s is None:
            return "no data"
        if self.settings_pending():
            return "Finish editing probe settings"
        ini = self.backend.controller_files()
        limits = getattr(ini, "limits", ()) or None    # mock: checked on send
        if limits is None and self.backend.mode is OperatingMode.OFFLINE:
            from machine import constants as C  # noqa: PLC0415
            limits = C.TRAVEL_IN                        # the mock's own travel
        if self.kind in OUTSIDE_KINDS and any(
                e.edit.isModified() for e in (self.out_size, self.out_margin, self.out_probe_z,
                                               self.out_clear_z, self.out_obstruction)):
            return "Finish the geometry entry before probing"
        return probe_block_reason(s, self.backend.mode, self.backend.probe_config(),
                                  self.cycle_settings(), limits, self.kind)

    def start_probe(self) -> Optional[CommandResult]:
        # The button state may predate a pending edit. Check before reading settings.
        why = self.block_reason(self._snap)
        self.measurement = None
        self.btn_apply.setEnabled(False)
        if why:
            self.chip_result.set(f"No measurement: {why}", "error")
            self.message.emit(f"Probe refused: {why}", "error")
            return None
        st = self.cycle_settings()
        r = self._send(self.backend.probe_cycle(self.kind, st))
        if r.ok:
            self._request = r.request_id
            self._started_kind = self.kind
            self._started_dirs = st.outside.dirs if st.outside else (1, 1)
            self.chip_result.set("Probing...", "info")
        else:
            self.chip_result.set(f"No measurement: {r.reason}", "error")
        return r

    def proposed(self):
        """The proposed G5x value (a tuple of X, Y for a bore)."""
        m = self.measurement
        if m is None:
            return None
        if isinstance(m, BoreMeasurement):
            return m.proposed(self.surface.value_in())
        return proposed_work_offset(m.kind, m.trip, m.tlo, m.g92, self.surface.value_in(),
                                    m.tip_d)

    def _tip_d(self, s: MachineSnapshot) -> float:
        return tip_diameter(s, self.backend.probe_config()) or 0.0

    def apply_block_reason(self, s: Optional[MachineSnapshot]) -> str:
        m = self.measurement
        if m is None:
            return "no measurement"
        if s is None or not s.connected:
            return "no link"
        offsets = s.offsets.wcs[s.offsets.active_index]
        current = tuple(offsets[:2]) if isinstance(m, BoreMeasurement) else offsets[m.axis]
        if current != m.g5x:
            return _OFFSET_CHANGED
        if self.surface.edit.isModified():
            return "Finish editing the surface position"
        if not m.same_setup(s, self._tip_d(s)):
            return "tool, tool length, tip size, work system or G92 changed: probe again"
        if s.probe_busy or not s.at_rest:
            return "wait for the machine to stop"
        return ""

    def apply(self) -> Optional[CommandResult]:
        s = self._snap
        why = self.apply_block_reason(s)
        if why:
            self.message.emit(f"Apply refused: {why}", "error")
            return None
        z = self.proposed()
        m = self.measurement
        if isinstance(m, BoreMeasurement):
            values = {0: z[0], 1: z[1]}
            text = (f"Applied: {m.wcs} X = {self.units.length(z[0])}, "
                    f"Y = {self.units.length(z[1])} (machine)")
        else:
            values = {m.axis: z}
            text = f"Applied: {m.wcs} {'XYZ'[m.axis]} = {self.units.length(z)} (machine)"
        r = self._send(self.backend.set_work_offset(m.wcs, values))
        if r.ok:
            self.chip_result.set(text, "ok")
            self.measurement = None
        return r

    # ------------------------------------------------------------- updates
    def update_snapshot(self, s: MachineSnapshot) -> None:
        cfg = self.backend.probe_config()
        unavailable = link_block_reason(s)
        field = self.out_obstruction
        if unavailable:
            # Discard pending text before disabling the editor can commit it on focus loss.
            if field.edit.isModified() or field.value_in() is not None:
                field.set_value_in(None)
                self._obstruction_key = ()
                self.lbl_obstruction.setText(
                    "Status interrupted. Enter the highest stock, fixture or clamp Z again.")
        else:
            self._expire_obstruction(s)
        self._snap = s
        field.setEnabled(not unavailable)
        # A returned link cannot establish what happened during the gap.
        # Forget local request IDs before consuming any delayed completion.
        if unavailable:
            if self._request or self.measurement is not None:
                self._request = ""
                self.measurement = None
                self.chip_result.set(f"{unavailable}: probe again", "error")
            if self._tool_request or self.tool_measurement is not None or self.calibration is not None:
                self._tool_request = ""
                self.tool_measurement = self.calibration = None
                self.chip_tool_result.set(f"{unavailable}: measure again", "error")
        for sid, chip in self.device_chips.items():
            if unavailable:
                chip.set("unavailable", "warn")
                continue
            p = s.probes.get(sid)
            if p is None or not p.present:
                chip.set("not installed", "idle")
            elif p.active is None:
                chip.set("unavailable", "warn")
            elif p.active:
                chip.set("contact", "warn")
            else:
                chip.set("ready, no contact", "ok")
        self.lbl_wcs.setText(f"({s.active_wcs})"
                             + (f"    probe is T{cfg.work_probe_tool}"
                                if cfg.work_probe_tool else ""))
        res = s.probe_result
        if self._request and res is not None and res.request_id == self._request \
                and not s.probe_busy:
            self._request = ""
            c = cycle_for(self._started_kind)
            o = s.offsets
            sk = self._started_kind
            if sk in (BORE, BOSS, CORNER) and res.ok and \
                    len(res.contacts) == (2 if sk == CORNER else 4):
                d = self._tip_d(s)
                if sk == CORNER:
                    fit = BoreFit(corner_point(res.contacts, self._started_dirs, d), 0.0, 0.0)
                else:
                    fit = (fit_bore if sk == BORE else fit_boss)(res.contacts, d)
                self.measurement = BoreMeasurement(
                    res.request_id, fit, s.tool, o.tool_length_in, d,
                    s.active_wcs, tuple(o.wcs[o.active_index][:2]), tuple(o.g92[:2]), sk)
                self.chip_result.set("Measured: check the values, then Apply", "info")
            elif res.ok and len(res.machine_in) == 3 and c is not None:
                o, a = s.offsets, c.axis
                self.measurement = Measurement(
                    res.request_id, c.key, a, res.machine_in[a], s.tool, o.tool_length_in,
                    self._tip_d(s), s.active_wcs, o.wcs[o.active_index][a], o.g92[a])
                self.chip_result.set("Measured: check the values, then Apply", "info")
            else:
                self.measurement = None
                self.chip_result.set(f"No measurement: {res.error}", "error")
        busy = s.probe_busy
        why = "probe cycle running" if busy else self.block_reason(s)
        self.chip_ready.set("Ready to probe" if not why else why, "ok" if not why else
                            ("info" if busy else "idle"))
        self.btn_probe.setEnabled(not why)
        apply_why = self.apply_block_reason(s)
        self.btn_apply.setEnabled(not apply_why)
        if self.measurement is not None and apply_why and "changed" in apply_why:
            if apply_why == _OFFSET_CHANGED:
                self.measurement = None
            self.chip_result.set(apply_why, "error")
        self._render_result()
        self._update_setter(s)
        self.cal.update_snapshot(s)

    def _render_result(self) -> None:
        m = self.measurement
        u = self.units
        if (m.kind if m else self.kind) in (BORE, BOSS, CORNER):
            self._render_bore(m)
            return
        c = cycle_for(m.kind if m else self.kind)
        L = c.letter
        feature = "Surface" if c.axis == 2 else f"{L} edge"
        for cap, text in zip(self.result_captions, (
                f"Measured: contact at machine {L}" + ("" if c.axis == 2 else
                                                        " (tip centre)"),
                f"{feature} reads now (active system)", f"Work offset {L} now",
                f"Proposed work offset {L}", "Change")):
            cap.setText(text)
        if m is None:
            for lab in (self.lbl_trip, self.lbl_now, self.lbl_current, self.lbl_proposed,
                        self.lbl_change):
                lab.setText("-")
            return
        z = self.proposed()
        self.lbl_trip.setText(u.length(m.trip))
        self.lbl_now.setText(u.length(m.reading_now()))
        self.lbl_current.setText(f"{m.wcs}  {u.length(m.g5x)}")
        self.lbl_proposed.setText(f"{m.wcs}  {u.length(z)}")
        self.lbl_change.setText(u.length(z - m.g5x))

    def _render_bore(self, m: Optional[BoreMeasurement]) -> None:
        u = self.units
        kind = m.kind if m else self.kind
        corner = kind == CORNER
        for cap, text in zip(self.result_captions, (
                "Measured corner (active system)" if corner else
                "Measured centre (active system)",
                "Faces" if corner else
                "Size X / Y  (difference)" if kind == BOSS else
                "Diameter X / Y  (out of round)",
                "Work offset X / Y now", "Proposed work offset X / Y", "Change X / Y")):
            cap.setText(text)
        labels = (self.lbl_trip, self.lbl_now, self.lbl_current, self.lbl_proposed,
                  self.lbl_change)
        if m is None:
            for lab in labels:
                lab.setText("-")
            return
        f, p = m.fit, self.proposed()
        self.lbl_trip.setText(f"X {u.length(f.centre_work[0])}  Y {u.length(f.centre_work[1])}")
        if corner:
            self.lbl_now.setText("one X face, one Y face (tip radius added)")
        else:
            self.lbl_now.setText(f"{u.length(f.diameter_x)} / {u.length(f.diameter_y)}  "
                                 f"({u.length(f.roundness, sign=False)})")
        self.lbl_current.setText(f"{m.wcs}  {u.length(m.g5x[0])} / {u.length(m.g5x[1])}")
        self.lbl_proposed.setText(f"{m.wcs}  {u.length(p[0])} / {u.length(p[1])}")
        self.lbl_change.setText(f"{u.length(p[0] - m.g5x[0])} / {u.length(p[1] - m.g5x[1])}")
