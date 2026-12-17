"""Tools tab: the mill tool table and manual tool changes.

The table shown is the CONTROLLER's table (LinuxCNC stat.tool_table in
SIM/LIVE, the mock's table offline), never a local copy. Edits go through
the backend, which validates them and refuses while a program is active.
Lengths are inch-native and shown in the display unit.

Mill-only: number, diameter, length offset (Z), the tool type and its
parameters (explicit fields, Jacob 2026-12-16 23:55Z; stored as a tag at the
start of the table comment, see machine/tool_shape.py) and a free-text note.
No lathe orientation, X offsets or nose radius.
"""

from __future__ import annotations

from math import isfinite
from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS
from gui.components.tool_view import ToolView
from gui.components.widgets import (
    Chip, LengthEntry, Section, big_button, caption, same_readback, value_label,
)
from gui.unit_state import UnitState
from machine.interface import (
    link_block_reason, mdi_block_reason, table_edit_block_reason, TOOL_NUMBER_MAX,
    CommandResult, MachineBackend, MachineSnapshot, ToolEntry,
)
from machine.tool_shape import (
    ANGLE_KINDS, BULL, DEFAULT_ANGLE, KINDS, LABELS, ToolSpec, format_comment, parse_comment,
    spec_problem, tag_problem,
)

_NO_WRITE = object()  # None is a valid prior row when adding a tool.
COLUMNS = ("Tool", "Diameter", "Length offset (Z)", "Type", "Note", "")


class ToolsTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._edit_block = "Waiting for controller data"
        self._unavailable = self._edit_block
        self._change_block = self._edit_block
        self._active_length = None
        self._tools: tuple = ()
        self._in_spindle = 0
        self._before_write = _NO_WRITE
        self._reload_required = False
        self._baseline: Optional[ToolEntry] = None
        self._initialized = False
        self._awaiting_refresh = False
        self._build()
        units.changed.connect(self._units_changed)

    def _units_changed(self, _units) -> None:
        self._fill_table(force=True)
        self.lbl_tlo.setText("--" if self._active_length is None else
                             self.units.length(self._active_length))

    @staticmethod
    def _problem(s: MachineSnapshot) -> str:
        reason = link_block_reason(s)
        if reason:
            return reason
        if len({t.number for t in s.tools}) != len(s.tools):
            return "duplicate tool numbers"
        if any(not isfinite(v) for t in s.tools for v in (t.z_offset_in, t.diameter_in)):
            return "invalid tool dimensions"
        return ""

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
                                    QHeaderView.ResizeToContents, QHeaderView.ResizeToContents,
                                    QHeaderView.Stretch, QHeaderView.ResizeToContents)):
            hh.setSectionResizeMode(col, mode)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.source_warning = QLabel()
        self.source_warning.setWordWrap(True)
        self.source_warning.setStyleSheet(f"color: {COLORS['status_warning']};")
        self.source_warning.hide()
        table_sec.body.addWidget(self.source_warning)
        table_sec.body.addWidget(self.table, 1)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(table_sec, 1)
        # Tool view (Jacob 2026-12-16 23:45Z) under the table, where there is room.
        left.addWidget(self._build_view(), 1)
        root.addLayout(left, 3)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._build_spindle())
        right.addWidget(self._build_editor())
        right.addStretch(1)
        col = QWidget()
        col.setLayout(right)
        root.addWidget(col, 2)
        self.entry_dia.committed.connect(lambda _v: self._update_view())
        self.entry_z.committed.connect(lambda _v: self._update_view())
        self.edit_comment.textChanged.connect(lambda _t: self._update_view())
        self.combo_type.currentIndexChanged.connect(self._type_changed)
        self.entry_dia.committed.connect(self._fields_changed)
        self.entry_corner.committed.connect(self._fields_changed)
        self.entry_flute.committed.connect(self._fields_changed)
        self.entry_flute.cleared.connect(self._fields_changed)
        self.spin_angle.valueChanged.connect(self._fields_changed)
        self.spin_flutes.valueChanged.connect(self._fields_changed)
        self._show_type_fields()
        self._update_view()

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
        # Explicit tool definition (Jacob 2026-12-16 23:55Z)
        self.combo_type = QComboBox()
        for kind in KINDS:
            self.combo_type.addItem(LABELS[kind], kind)
        self.entry_corner = LengthEntry(self.units, 0.0)
        self.spin_angle = QDoubleSpinBox()
        self.spin_angle.setRange(0.0, 179.0)
        self.spin_angle.setDecimals(1)
        self.spin_angle.setSuffix(" \u00b0")
        self.spin_angle.setToolTip("Included point angle (drill 118, spot or chamfer 90)")
        self.entry_flute = LengthEntry(self.units, None, optional=True)
        self.entry_flute.edit.setPlaceholderText("auto")
        self.entry_flute.setToolTip("Cutting length. Leave empty to draw it from the diameter.")
        self.spin_flutes = QSpinBox()
        self.spin_flutes.setRange(0, 16)
        self.spin_flutes.setSpecialValueText("not set")
        self.edit_comment = QLineEdit()
        self.edit_comment.setPlaceholderText("e.g. 2-flute carbide, Harvey 12345")
        self.edit_comment.setMaxLength(80)
        self._field_rows = {}
        for r, (cap, w) in enumerate((("Tool number", self.spin_number),
                                      ("Diameter", self.entry_dia),
                                      ("Length offset (Z)", self.entry_z),
                                      ("Type", self.combo_type),
                                      ("Corner radius", self.entry_corner),
                                      ("Point angle", self.spin_angle),
                                      ("Flute length", self.entry_flute),
                                      ("Flutes", self.spin_flutes),
                                      ("Note", self.edit_comment))):
            lab = caption(cap)
            grid.addWidget(lab, r, 0)
            grid.addWidget(w, r, 1)
            self._field_rows[w] = lab
        sec.body.addLayout(grid)
        self.lbl_guessed = caption("")
        self.lbl_guessed.setWordWrap(True)
        self.lbl_guessed.setStyleSheet(f"color: {COLORS['status_warning']};")
        self.lbl_guessed.hide()
        sec.body.addWidget(self.lbl_guessed)
        self.chip_edit = Chip("New tool", "idle")
        sec.body.addWidget(self.chip_edit)
        self.btn_reload = big_button("Discard draft and reload tool")
        self.btn_reload.clicked.connect(self._reload_editor)
        self.btn_reload.hide()
        sec.body.addWidget(self.btn_reload)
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

    def _build_view(self) -> Section:
        sec = Section("Tool view")
        self.tool_view = ToolView(self.units)
        sec.body.addWidget(self.tool_view, 1)
        return sec

    def _update_view(self) -> None:
        """Draw the tool as it stands in the editor (what Save would write)."""
        if not hasattr(self, "tool_view"):
            return
        self.tool_view.set_tool(self.spin_number.value(), self.entry_dia.value_in() or 0.0,
                                self.entry_z.value_in() or 0.0, self.editor_spec())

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

    def editor_spec(self) -> ToolSpec:
        kind = self.combo_type.currentData()
        return ToolSpec(kind,
                        (self.entry_corner.value_in() or 0.0) if kind == BULL else 0.0,
                        self.spin_angle.value() if kind in ANGLE_KINDS else 0.0,
                        self.entry_flute.value_in() or 0.0,
                        self.spin_flutes.value())

    def editor_entry(self) -> ToolEntry:
        for e in (self.entry_dia, self.entry_z, self.entry_corner, self.entry_flute):
            e.resolve_before_unit_change()            # commit a typed but unfinished value
        spec, note = self.editor_spec(), self.edit_comment.text()
        loaded = getattr(self, "_loaded_fields", None)
        if loaded and (spec, note.strip()) == loaded[:2]:
            comment = loaded[2]          # untouched: keep the table's text exactly
        else:
            comment = format_comment(spec, note)
        return ToolEntry(self.spin_number.value(), self.entry_z.value_in(),
                         self.entry_dia.value_in(), comment)

    def _show_type_fields(self) -> None:
        kind = self.combo_type.currentData()
        for w, show in ((self.entry_corner, kind == BULL),
                        (self.spin_angle, kind in ANGLE_KINDS)):
            w.setVisible(show)
            self._field_rows[w].setVisible(show)

    def _type_changed(self, _i=None) -> None:
        kind = self.combo_type.currentData()
        if kind in ANGLE_KINDS and not self.spin_angle.value() > 0:
            self.spin_angle.setValue(DEFAULT_ANGLE[kind])
        self._fields_changed()

    def _fields_changed(self, *_a) -> None:
        self._show_type_fields()
        self._refresh_editor_state()
        self._update_view()

    def _load_editor(self, t: ToolEntry) -> None:
        self.spin_number.blockSignals(True)
        self.spin_number.setValue(t.number)
        self.spin_number.blockSignals(False)
        self.entry_dia.set_value_in(t.diameter_in)
        self.entry_z.set_value_in(t.z_offset_in)
        spec, note, tagged = parse_comment(t.comment)
        widgets = (self.combo_type, self.spin_angle, self.spin_flutes, self.edit_comment)
        for w in widgets:
            w.blockSignals(True)
        self.combo_type.setCurrentIndex(max(self.combo_type.findData(spec.kind), 0))
        self.entry_corner.set_value_in(spec.corner_in)
        self.spin_angle.setValue(spec.angle_deg or DEFAULT_ANGLE.get(spec.kind, 0.0))
        self.entry_flute.set_value_in(spec.flute_in or None)
        self.spin_flutes.setValue(spec.flutes)
        self.edit_comment.setMaxLength(max(80, len(note.encode("utf-16-le")) // 2))
        self.edit_comment.setText(note)
        for w in widgets:
            w.blockSignals(False)
        self._loaded_fields = (self.editor_spec(), note.strip(), t.comment)
        exists = self._tool(t.number) is not None
        bad_tag = tag_problem(t.comment)
        self.lbl_guessed.setText(
            f"Stored fields unreadable ({bad_tag}): none of its numbers are used. "
            "Re-enter the fields; the old comment is kept in Note." if bad_tag else
            "Type guessed from the old comment, not stored yet. "
            "Saving any change to this tool stores the fields.")
        self.lbl_guessed.setVisible(exists and not tagged)
        self._show_type_fields()
        self._before_write = _NO_WRITE
        self._reload_required = False
        self._baseline = self._tool(t.number)
        self._refresh_editor_state()
        self._update_view()

    def _reload_editor(self) -> None:
        n = self.spin_number.value()
        self._load_editor(self._tool(n) or ToolEntry(n))

    def _conflict(self) -> str:
        n = self.spin_number.value()
        if self._awaiting_refresh:
            return "Waiting for the updated tool table"
        if self._before_write is not _NO_WRITE and not self._reload_required:
            return "Waiting for tool readback. Reload to discard the draft."
        if self._reload_required or not same_readback(self._tool(n), self._baseline):
            return f"T{n} changed. Reload before continuing."
        return ""

    def _refresh_editor_state(self) -> None:
        n = self.spin_number.value()
        exists = self._tool(n) is not None
        # A later matching row cannot undo an observed replacement.
        observed = self._tool(n)
        if not self._awaiting_refresh:
            if same_readback(observed, self._baseline):
                self._before_write = _NO_WRITE
            elif not same_readback(self._before_write, observed):
                self._reload_required = True
        conflict = self._conflict()
        fields = spec_problem(self.editor_spec(), self.entry_dia.value_in() or 0.0)
        if conflict:
            self.chip_edit.set(conflict, "warn")
        elif fields:
            self.chip_edit.set(fields, "warn")
        else:
            self.chip_edit.set(f"Editing T{n}" if exists else f"T{n} is new: Save adds it",
                               "ok" if exists else "idle")
        self.btn_reload.setVisible(bool(conflict) and not self._awaiting_refresh)
        self.btn_reload.setEnabled(not self._edit_block)
        self.btn_reload.setToolTip(self._edit_block)
        block = self._edit_block or conflict
        self.btn_save.setEnabled(not (block or fields))
        self.btn_delete.setEnabled(not block and exists and n != self._in_spindle)
        self.btn_save.setToolTip(block or fields)
        self.btn_delete.setToolTip(block)
        self.btn_change.setEnabled(exists and not conflict and not self._change_block)
        self.btn_change.setToolTip(self._change_block or conflict)

    # ------------------------------------------------------------ actions
    def _refuse_conflict(self) -> bool:
        snapshot = self.backend.snapshot
        conflict = self._unavailable or self._problem(snapshot) or self._conflict()
        n = self.spin_number.value()
        latest = next((t for t in snapshot.tools if t.number == n), None)
        if not conflict and not same_readback(latest, self._baseline):
            self._reload_required = True
            self._refresh_editor_state()
            conflict = f"T{n} changed. Wait for the table to refresh."
        if conflict:
            self.message.emit(conflict, "error")
        return bool(conflict)

    def save_tool(self) -> Optional[CommandResult]:
        if self._refuse_conflict():
            return None
        entry = self.editor_entry()
        result = self.backend.set_tool(entry)
        if result.ok:
            self._awaiting_refresh = True
            self._before_write = self._baseline
            self._baseline = entry
            self._refresh_editor_state()
        return self._send(result)

    def delete_tool(self) -> Optional[CommandResult]:
        if self._refuse_conflict():
            return None
        result = self.backend.delete_tool(self.spin_number.value())
        if result.ok:
            self._awaiting_refresh = True
            previous = self._baseline
            # Clear the deleted dimensions while waiting for table readback.
            self._load_editor(ToolEntry(self.spin_number.value()))
            self._before_write = previous
            self._baseline = None
            self._refresh_editor_state()
        return self._send(result)

    def change_tool(self) -> Optional[CommandResult]:
        if self._refuse_conflict():
            return None
        return self._send(self.backend.change_tool(self.spin_number.value()))

    def _on_select(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if rows:
            t = self._tool(int(self.table.item(rows[0].row(), 0).data(Qt.UserRole)))
            if t:
                self._load_editor(t)

    def _on_number_changed(self, n: int) -> None:
        self._load_editor(self._tool(n) or ToolEntry(n))

    # ------------------------------------------------------------ updates
    def _fill_table(self, force: bool = False) -> None:
        selected = self.spin_number.value()
        u = self.units.suffix
        self.table.setHorizontalHeaderLabels(
            ("Tool", f"Diameter ({u})", f"Length offset Z ({u})", "Type", "Note", ""))
        self.table.blockSignals(True)
        if self._unavailable:
            self.table.setRowCount(0)
            self.table.blockSignals(False)
            return
        self.table.setRowCount(len(self._tools))
        for r, t in enumerate(self._tools):
            spec, note, tagged = parse_comment(t.comment)
            cells = (f"T{t.number}", self.units.length(t.diameter_in, sign=False),
                     self.units.length(t.z_offset_in),
                     LABELS[spec.kind] + ("" if tagged else
                                          " (bad fields)" if tag_problem(t.comment) else " ?"),
                     note,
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
        problem = self._problem(s)
        transition = problem != self._unavailable
        self._unavailable = problem
        if transition:
            for widget in (self.table, self.spin_number, self.entry_dia,
                           self.entry_z, self.edit_comment):
                widget.setEnabled(not problem)
        if problem:
            self._active_length = None
            self._edit_block = self._change_block = problem
            if transition:
                self._fill_table()
            self.lbl_spindle_tool.setText("--")
            self.lbl_tlo.setText("--")
            self.chip_tlo.set(f"Compensation unavailable: {problem}", "warn")
            self.chip_edit.set("Tool table unavailable", "warn")
            for button in (self.btn_change, self.btn_reload, self.btn_save, self.btn_delete):
                button.setEnabled(False)
                button.setToolTip(problem)
            return
        changed = transition or s.tools != self._tools or s.tool != self._in_spindle
        block = table_edit_block_reason(s)
        change_block = mdi_block_reason(s)
        lock_changed = block != self._edit_block or change_block != self._change_block
        self._change_block = change_block
        self._edit_block = block
        self._tools = s.tools
        self.source_warning.setText(s.tool_source_warning)
        self.source_warning.setVisible(bool(s.tool_source_warning))
        self._in_spindle = s.tool
        if changed:
            self._fill_table()
        if not self._initialized:
            self._initialized = True
            self._reload_editor()
        if changed or lock_changed or self._awaiting_refresh:
            self._awaiting_refresh = False
            self._refresh_editor_state()
        self.lbl_spindle_tool.setText(f"T{s.tool}" if s.tool else "none")
        tlo = s.offsets.tool_length_in
        self._active_length = tlo if isfinite(tlo) else None
        self.lbl_tlo.setText(self.units.length(tlo) if isfinite(tlo) else "--")
        current = self._tool(s.tool)
        if not isfinite(tlo):
            self.chip_tlo.set("Active length unavailable", "warn")
        elif s.tool and current is None:
            self.chip_tlo.set(f"Compensation unavailable: T{s.tool} missing from table", "warn")
        elif s.tool and abs(current.z_offset_in - tlo) > 1e-9:
            self.chip_tlo.set("Table length differs from the active offset: change tool or "
                              "G43 to apply", "warn")
        elif s.tool:
            self.chip_tlo.set("Length compensation matches the table", "ok")
        else:
            self.chip_tlo.set("No tool in the spindle", "idle")
