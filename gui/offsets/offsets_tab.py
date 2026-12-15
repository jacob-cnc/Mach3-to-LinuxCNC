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
from gui.components.widgets import Chip, LengthEntry, Section, big_button, caption, value_label
from gui.unit_state import UnitState
from machine.interface import (
    WCS_NAMES, CommandResult, MachineBackend, MachineSnapshot, OffsetTable, mdi_block_reason,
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
        self._build()
        units.changed.connect(lambda _u: self._fill(force=True))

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

    def set_axis(self, axis: int) -> CommandResult:
        return self._send(self.backend.set_work_offset(self.selected_name,
                                                       {axis: self._value(axis)}))

    def set_all(self) -> CommandResult:
        return self._send(self.backend.set_work_offset(
            self.selected_name, {a: self._value(a) for a in range(3)}))

    def activate(self) -> CommandResult:
        return self._send(self.backend.select_wcs(self.selected_name))

    def clear_g92(self) -> CommandResult:
        return self._send(self.backend.clear_g92())

    def _on_select(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows or rows[0].row() >= len(WCS_NAMES):
            return
        self.select(rows[0].row())

    def select(self, index: int) -> None:
        self._selected = index
        self.lbl_editing.setText(f"Editing {WCS_NAMES[index]}")
        if self._table is not None:
            for a, e in enumerate(self.entries):
                e.set_value_in(self._table.wcs[index][a])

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
            cells = (name, *(self.units.length(v) for v in vals),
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

    def update_snapshot(self, s: MachineSnapshot) -> None:
        block = mdi_block_reason(s)
        for button in (*self.set_buttons, self.btn_set_all, self.btn_activate, self.btn_clear_g92):
            button.setEnabled(not block)
            button.setToolTip(block)
        t = s.offsets
        if t != self._table:
            first = self._table is None
            self._table = t
            self._fill()
            if first:
                self.select(t.active_index)
        self.lbl_source.setText(t.source_note)
        self.lbl_active.setText(WCS_NAMES[t.active_index])
        self.lbl_tlo.setText(self.units.length(t.tool_length_in))
        self.lbl_g92.setText("  ".join(self.units.length(v) for v in t.g92))
        if any(abs(v) > 1e-12 for v in t.g92):
            self.chip_g92.set("G92 shift active: it adds to every system", "warn")
        else:
            self.chip_g92.set("No G92 shift", "ok")
