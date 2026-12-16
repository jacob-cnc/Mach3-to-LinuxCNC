"""Offsets tab: work offsets G54-G59.3, G92 and the active tool length.

Values come from the controller. In SIM/LIVE the active system is read
live from LinuxCNC status; the other eight come from the parameter file,
which LinuxCNC rewrites when the interpreter re-synchronises (after MDI the
backend returns to MANUAL, which does that). Each row says which it is.

Setting a value is G10 L2 for one axis of one system. Touch-off relative to
the tool stays on the Manual tab (G10 L20). Values are inch-native and shown
in the display unit; the backend converts to the interpreter's G20/G21.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS
from gui.components.widgets import (
    Chip, LengthEntry, Section, big_button, caption, same_readback, value_label,
)
from gui.unit_state import UnitState
from machine.interface import (
    WCS_NAMES, CommandResult, CommandStatus, MachineBackend, MachineSnapshot, OffsetTable,
    link_block_reason, mdi_block_reason,
)


class OffsetsTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._table: Optional[OffsetTable] = None
        self._selected = 0
        self._reload_required = False
        self._before_write = None
        self._baseline = None
        self._rounded = None
        self._available = False
        self._snap = None
        self._build()
        units.changed.connect(self._units_changed)

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(12)

        sec = Section("Work offsets  (from the controller)")
        self.table = QTableWidget(len(WCS_NAMES) + 1, 6)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hh = self.table.horizontalHeader()
        for c in range(6):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c == 5 else
                                    QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_select)
        sec.body.addWidget(self.table, 1)
        self.lbl_source = QLabel("")
        self.lbl_source.setWordWrap(True)
        self.lbl_source.setStyleSheet(f"color: {COLORS['text_subtle']}; "
                                      f"font-size: {FONTS['small_size']}pt;")
        sec.body.addWidget(self.lbl_source)
        root.addWidget(sec, 3)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._build_active())
        right.addWidget(self._build_editor())
        right.addStretch(1)
        col = QWidget()
        col.setLayout(right)
        root.addWidget(col, 2)

    def _build_active(self) -> Section:
        sec = Section("Active")
        grid = QGridLayout()
        self.lbl_active = value_label("G54")
        self.lbl_tlo = value_label("-")
        self.lbl_g92 = value_label("-")
        for r, (cap, lab) in enumerate((("Coordinate system", self.lbl_active),
                                        ("Tool length (G43)", self.lbl_tlo),
                                        ("G92 shift", self.lbl_g92))):
            grid.addWidget(caption(cap), r, 0)
            grid.addWidget(lab, r, 1)
        sec.body.addLayout(grid)
        self.chip_g92 = Chip("", "idle")
        sec.body.addWidget(self.chip_g92)
        self.btn_clear_g92 = big_button("Clear G92 (G92.1)")
        self.btn_clear_g92.clicked.connect(self.clear_g92)
        sec.body.addWidget(self.btn_clear_g92)
        return sec

    def _build_editor(self) -> Section:
        sec = Section("Set offset")
        self.lbl_editing = value_label("G54")
        sec.body.addWidget(self.lbl_editing)
        self.btn_reload = big_button("Reload row and discard draft")
        self.btn_reload.clicked.connect(lambda: self.select(self._selected))
        self.btn_reload.hide()
        sec.body.addWidget(self.btn_reload)
        grid = QGridLayout()
        self.entries = []
        self.set_buttons = []
        for i, ax in enumerate("XYZ"):
            e = LengthEntry(self.units, 0.0)
            b = big_button(f"Set {ax}")
            b.clicked.connect(lambda _c=False, a=i: self.set_axis(a))
            grid.addWidget(caption(ax), i, 0)
            grid.addWidget(e, i, 1)
            grid.addWidget(b, i, 2)
            self.entries.append(e)
            self.set_buttons.append(b)
        sec.body.addLayout(grid)
        row = QHBoxLayout()
        self.btn_set_all = big_button("Set X, Y and Z")
        self.btn_set_all.clicked.connect(self.set_all)
        self.btn_activate = big_button("Make active")
        self.btn_activate.clicked.connect(self.activate)
        row.addWidget(self.btn_set_all)
        row.addWidget(self.btn_activate)
        sec.body.addLayout(row)
        note = QLabel("Values are the machine position of the work zero (G10 L2). To zero on "
                      "the part with the current tool, use touch-off on the Manual tab.")
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {COLORS['text_subtle']}; font-size: {FONTS['small_size']}pt;")
        sec.body.addWidget(note)
        return sec

    # ------------------------------------------------------------ actions
    def _send(self, r: CommandResult) -> CommandResult:
        if r.ok:
            self.message.emit(f"{r.command}: accepted ({r.request_id})", "ok")
        else:
            self.message.emit(f"{r.command}: {r.status.value} - {r.reason} ({r.request_id})",
                              "error")
        return r

    @property
    def selected_name(self) -> str:
        return WCS_NAMES[self._selected]

    def _value(self, axis: int) -> float:
        e = self.entries[axis]
        e.resolve_before_unit_change()
        return e.value_in()

    def _conflict(self, s: MachineSnapshot) -> str:
        if not s.offsets.wcs_available[self._selected]:
            return f"{self.selected_name} offsets unavailable. Check the source."
        changed = not same_readback(self._baseline, s.offsets.wcs[self._selected])
        # A second click can still see the old row before our own readback.
        if (changed and self._rounded is not None
                and same_readback(s.offsets.wcs[self._selected], self._before_write)):
            return "Waiting for offset readback. Reload to discard the draft."
        if changed:
            self._reload_required = True
        if changed or self._reload_required:
            return f"{self.selected_name} changed. Reload the row before setting or activating offsets."
        return ""

    def _row_block_reason(self, current: MachineSnapshot) -> str:
        # Check again at dispatch in case the backend polled since the last paint.
        why = link_block_reason(current)
        if not why:
            if not self._available:
                why = "Wait for a fresh offset display"
            else:
                why = self._conflict(self._snap) or self._conflict(current)
        return why

    def _write(self, axes) -> CommandResult:
        current = self.backend.snapshot
        why = self._row_block_reason(current)
        if why:
            return self._send(self.backend._finish("set_work_offset", self.selected_name,
                                                   CommandStatus.REJECTED, why))
        values = {a: self._value(a) for a in axes}
        result = self.backend.set_work_offset(self.selected_name, values)
        if result.ok:
            # Only a matching readback can confirm our own change.
            self._before_write = self._baseline
            self._baseline = tuple(values.get(a, v) for a, v in enumerate(self._baseline))
            # The native adapter formats only the submitted axes to six decimals.
            scale = 25.4 if current.program_units == "G21" else 1.0
            self._rounded = tuple(float(f"{v * scale:.6f}") / scale if a in values else v
                                  for a, v in enumerate(self._baseline))
        return self._send(result)

    def set_axis(self, axis: int) -> CommandResult:
        return self._write((axis,))

    def set_all(self) -> CommandResult:
        return self._write(range(3))

    def activate(self) -> CommandResult:
        current = self.backend.snapshot
        why = self._row_block_reason(current)
        if why:
            return self._send(self.backend._finish("select_wcs", self.selected_name,
                                                   CommandStatus.REJECTED, why))
        return self._send(self.backend.select_wcs(self.selected_name))

    def clear_g92(self) -> CommandResult:
        current = self.backend.snapshot
        why = link_block_reason(current)
        if not why and (not self._available or self._table.g92 != current.offsets.g92):
            why = "Review the refreshed G92 shift before clearing it"
        if why:
            return self._send(self.backend._finish("clear_g92", "G92.1",
                                                   CommandStatus.REJECTED, why))
        return self._send(self.backend.clear_g92())

    def _on_select(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows or rows[0].row() >= len(WCS_NAMES):
            return
        self.select(rows[0].row())

    def select(self, index: int) -> None:
        if not self._available:
            return
        if self._table is not None and not self._table.wcs_available[index]:
            self.table.blockSignals(True)
            self.table.selectRow(self._selected)
            self.table.blockSignals(False)
            self.message.emit(f"{WCS_NAMES[index]} offsets unavailable", "warn")
            return
        self._selected = index
        if self._table is not None:
            self._reload_required = False
            self._baseline = self._table.wcs[index]
            self._rounded = None
            for a, e in enumerate(self.entries):
                e.set_value_in(self._baseline[a])
            self._controls(self._snap)

    # ------------------------------------------------------------ updates
    def _fill(self, force: bool = False) -> None:
        t = self._table
        if t is None:
            return
        u = self.units.suffix
        self.table.setHorizontalHeaderLabels(
            ("System", f"X ({u})", f"Y ({u})", f"Z ({u})", "", "Source"))
        self.table.blockSignals(True)
        rows = [(WCS_NAMES[i], t.wcs[i], i == t.active_index,
                 "controller (live)" if t.wcs_live[i] else "parameter file")
                for i in range(len(WCS_NAMES))]
        rows.append(("G92", t.g92, any(abs(v) > 1e-12 for v in t.g92), "controller (live)"))
        for r, (name, vals, active, src) in enumerate(rows):
            known = r == len(WCS_NAMES) or t.wcs_available[r]
            if not known:
                src = "unavailable"
            cells = (name, *(self.units.length(v) if known else "--" for v in vals),
                     "active" if active else "", src)
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if 1 <= c <= 3:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if active:
                    item.setForeground(QColor(COLORS['text_primary']))
                    item.setBackground(QColor(COLORS['status_ok']))
                if r == len(WCS_NAMES):
                    item.setFlags(item.flags() & ~Qt.ItemIsSelectable)
                self.table.setItem(r, c, item)
        self.table.selectRow(self._selected)
        self.table.blockSignals(False)

    def _controls(self, s: MachineSnapshot) -> None:
        block = mdi_block_reason(s)
        conflict = self._conflict(s) if self._available else ""
        known = self._available and s.offsets.wcs_available[self._selected]
        self.btn_reload.setVisible(bool(conflict) and known)
        for entry in self.entries:
            entry.setEnabled(known)
        self.lbl_editing.setText(conflict or f"Editing {self.selected_name}")
        row_actions = (*self.set_buttons, self.btn_set_all, self.btn_activate)
        for button in (*row_actions, self.btn_clear_g92):
            reason = block or (conflict if button in row_actions else "")
            if button is self.btn_activate and not known:
                reason = "Offsets unavailable"
            button.setEnabled(not reason)
            button.setToolTip(reason)

    def _units_changed(self, _units) -> None:
        if self._available:
            self._fill()
            self._readouts(self._table)

    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._snap = s
        available = not link_block_reason(s)
        transition = self._available != available
        self._available = available
        self.table.setEnabled(available)
        if not available:
            if transition or self.table.item(0, 1) is None:
                self.table.blockSignals(True)
                for row in range(self.table.rowCount()):
                    for col in range(self.table.columnCount()):
                        self.table.setItem(row, col, QTableWidgetItem("--"))
                self.table.blockSignals(False)
            self._controls(s)
            self.lbl_editing.setText(f"{self.selected_name} draft unavailable")
            self.lbl_source.setText(link_block_reason(s))
            for label in (self.lbl_active, self.lbl_tlo, self.lbl_g92):
                label.setText("--")
            self.chip_g92.set("G92 shift unavailable", "warn")
            return
        t = s.offsets
        if self._rounded is not None and t.wcs_available[self._selected]:
            observed = t.wcs[self._selected]
            if same_readback(observed, self._rounded):
                self._baseline = observed
            if (same_readback(observed, self._baseline)
                    or not same_readback(observed, self._before_write)):
                self._rounded = None
        if transition or t != self._table:
            first = self._table is None
            self._table = t
            if first:
                self._selected = t.active_index
            self._fill()
            if first:
                self.select(t.active_index)
        self._controls(s)
        self._readouts(t)

    def _readouts(self, t: OffsetTable) -> None:
        self.lbl_source.setText(t.source_note)
        self.lbl_active.setText(WCS_NAMES[t.active_index])
        self.lbl_tlo.setText(self.units.length(t.tool_length_in))
        self.lbl_g92.setText("  ".join(self.units.length(v) for v in t.g92))
        if any(abs(v) > 1e-12 for v in t.g92):
            self.chip_g92.set("G92 shift active: it adds to every system", "warn")
        else:
            self.chip_g92.set("No G92 shift", "ok")
