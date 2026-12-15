"""Tools tab: the mill tool table and manual tool changes.

The table shown is the CONTROLLER's table (LinuxCNC stat.tool_table in
SIM/LIVE, the mock's table offline), never a local copy. Edits go through
the backend, which validates them and refuses while a program is active.
Lengths are inch-native and shown in the display unit.

Mill-only: number, diameter, length offset (Z) and comment. No lathe
orientation, X offsets or nose radius (lathe tooling is not imported).
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS
from gui.components.widgets import (
    Chip, LengthEntry, Section, big_button, caption, value_label,
)
from gui.unit_state import UnitState
from machine.interface import (
    table_edit_block_reason, TOOL_NUMBER_MAX, CommandResult, MachineBackend, MachineSnapshot, ToolEntry,
)

COLUMNS = ("Tool", "Diameter", "Length offset (Z)", "Comment", "")


class ToolsTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._edit_block = "Waiting for controller data"
        self._tools: tuple = ()
        self._in_spindle = 0
        self._editor_from: Optional[int] = None    # tool number the editor was loaded from
        self._build()
        units.changed.connect(lambda _u: self._fill_table(force=True))

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(12)

        table_sec = Section("Tool table  (from the controller)")
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hh = self.table.horizontalHeader()
        for col, mode in enumerate((QHeaderView.ResizeToContents, QHeaderView.ResizeToContents,
                                    QHeaderView.ResizeToContents, QHeaderView.Stretch,
                                    QHeaderView.ResizeToContents)):
            hh.setSectionResizeMode(col, mode)
        self.table.itemSelectionChanged.connect(self._on_select)
        table_sec.body.addWidget(self.table, 1)
        root.addWidget(table_sec, 3)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._build_spindle())
        right.addWidget(self._build_editor())
        right.addStretch(1)
        col = QWidget()
        col.setLayout(right)
        root.addWidget(col, 2)

    def _build_spindle(self) -> Section:
        sec = Section("In the spindle")
        grid = QGridLayout()
        self.lbl_spindle_tool = value_label("T0")
        self.lbl_tlo = value_label("-")
        grid.addWidget(caption("Tool"), 0, 0)
        grid.addWidget(self.lbl_spindle_tool, 0, 1)
        grid.addWidget(caption("Active length offset"), 1, 0)
        grid.addWidget(self.lbl_tlo, 1, 1)
        sec.body.addLayout(grid)
        self.chip_tlo = Chip("", "idle")
        sec.body.addWidget(self.chip_tlo)
        return sec

    def _build_editor(self) -> Section:
        sec = Section("Edit tool")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        self.spin_number = QSpinBox()
        self.spin_number.setRange(1, TOOL_NUMBER_MAX)
        self.spin_number.valueChanged.connect(self._on_number_changed)
        self.entry_dia = LengthEntry(self.units, 0.0)
        self.entry_z = LengthEntry(self.units, 0.0)
        self.edit_comment = QLineEdit()
        self.edit_comment.setPlaceholderText("e.g. 1/8 in 2-flute carbide")
        self.edit_comment.setMaxLength(80)
        for r, (cap, w) in enumerate((("Tool number", self.spin_number),
                                      ("Diameter", self.entry_dia),
                                      ("Length offset (Z)", self.entry_z),
                                      ("Comment", self.edit_comment))):
            grid.addWidget(caption(cap), r, 0)
            grid.addWidget(w, r, 1)
        sec.body.addLayout(grid)
        self.chip_edit = Chip("New tool", "idle")
        sec.body.addWidget(self.chip_edit)
        row = QHBoxLayout()
        self.btn_save = big_button("Save tool")
        self.btn_save.clicked.connect(self.save_tool)
        self.btn_delete = big_button("Delete", "btn_danger")
        self.btn_delete.clicked.connect(self.delete_tool)
        self.btn_change = big_button("Change to this tool")
        self.btn_change.setToolTip("Manual tool change: M6 T<n>, then G43 length compensation")
        self.btn_change.clicked.connect(self.change_tool)
        for b in (self.btn_save, self.btn_delete, self.btn_change):
            row.addWidget(b)
        sec.body.addLayout(row)
        note = QLabel("Edits replace the controller's table and are refused while a program "
                      "is active. The length of the tool in the spindle applies at the next "
                      "tool change or G43.")
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {COLORS['text_subtle']}; font-size: {FONTS['small_size']}pt;")
        sec.body.addWidget(note)
        return sec

    # ------------------------------------------------------------ helpers
    def _tool(self, number: int) -> Optional[ToolEntry]:
        return next((t for t in self._tools if t.number == number), None)

    def _send(self, r: CommandResult) -> CommandResult:
        if r.ok:
            self.message.emit(f"{r.command}: accepted ({r.request_id})", "ok")
        else:
            self.message.emit(f"{r.command}: {r.status.value} - {r.reason} ({r.request_id})",
                              "error")
        return r

    def editor_entry(self) -> ToolEntry:
        for e in (self.entry_dia, self.entry_z):
            e.resolve_before_unit_change()            # commit a typed but unfinished value
        return ToolEntry(self.spin_number.value(), self.entry_z.value_in(),
                         self.entry_dia.value_in(), self.edit_comment.text().strip())

    def _load_editor(self, t: ToolEntry) -> None:
        self.spin_number.blockSignals(True)
        self.spin_number.setValue(t.number)
        self.spin_number.blockSignals(False)
        self.entry_dia.set_value_in(t.diameter_in)
        self.entry_z.set_value_in(t.z_offset_in)
        self.edit_comment.setText(t.comment)
        self._editor_from = t.number
        self._refresh_editor_state()

    def _refresh_editor_state(self) -> None:
        n = self.spin_number.value()
        exists = self._tool(n) is not None
        self.chip_edit.set(f"Editing T{n}" if exists else f"T{n} is new: Save adds it",
                           "ok" if exists else "idle")
        self.btn_save.setEnabled(not self._edit_block)
        self.btn_delete.setEnabled(not self._edit_block and exists and n != self._in_spindle)
        self.btn_save.setToolTip(self._edit_block)
        self.btn_delete.setToolTip(self._edit_block)
        self.btn_change.setEnabled(exists)

    # ------------------------------------------------------------ actions
    def save_tool(self) -> CommandResult:
        return self._send(self.backend.set_tool(self.editor_entry()))

    def delete_tool(self) -> CommandResult:
        return self._send(self.backend.delete_tool(self.spin_number.value()))

    def change_tool(self) -> CommandResult:
        return self._send(self.backend.change_tool(self.spin_number.value()))

    def _on_select(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if rows:
            t = self._tool(int(self.table.item(rows[0].row(), 0).data(Qt.UserRole)))
            if t:
                self._load_editor(t)

    def _on_number_changed(self, n: int) -> None:
        self._editor_from = None
        t = self._tool(n)
        if t:
            self._load_editor(t)
        else:
            self._refresh_editor_state()

    # ------------------------------------------------------------ updates
    def _fill_table(self, force: bool = False) -> None:
        selected = self.spin_number.value()
        u = self.units.suffix
        self.table.setHorizontalHeaderLabels(
            ("Tool", f"Diameter ({u})", f"Length offset Z ({u})", "Comment", ""))
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._tools))
        for r, t in enumerate(self._tools):
            cells = (f"T{t.number}", self.units.length(t.diameter_in, sign=False),
                     self.units.length(t.z_offset_in), t.comment,
                     "in spindle" if t.number == self._in_spindle else "")
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setData(Qt.UserRole, t.number)
                if c in (1, 2):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if t.number == self._in_spindle:
                    item.setForeground(QColor(COLORS['text_primary']))
                    item.setBackground(QColor(COLORS['status_ok']))
                self.table.setItem(r, c, item)
            if t.number == selected:
                self.table.selectRow(r)
        self.table.blockSignals(False)

    def update_snapshot(self, s: MachineSnapshot) -> None:
        changed = s.tools != self._tools or s.tool != self._in_spindle
        block = table_edit_block_reason(s)
        lock_changed = block != self._edit_block
        self._edit_block = block
        self._tools = s.tools
        self._in_spindle = s.tool
        if changed:
            self._fill_table()
            n = self.spin_number.value()
            t = self._tool(n)
            if t is not None and self._editor_from != n:
                self._load_editor(t)              # the typed number just appeared
        if changed or lock_changed:
            self._refresh_editor_state()
        self.lbl_spindle_tool.setText(f"T{s.tool}" if s.tool else "none")
        tlo = s.offsets.tool_length_in
        self.lbl_tlo.setText(self.units.length(tlo))
        current = self._tool(s.tool)
        if s.tool and current and abs(current.z_offset_in - tlo) > 1e-9:
            self.chip_tlo.set("Table length differs from the active offset: change tool or "
                              "G43 to apply", "warn")
        elif s.tool:
            self.chip_tlo.set("Length compensation matches the table", "ok")
        else:
            self.chip_tlo.set("No tool in the spindle", "idle")
