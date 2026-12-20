"""Read-only table of the loaded program's tools (Run tab setup panel).

The Run tab builds the rows; this widget only shows them. A row is
(tool, state text, severity, advisory text):

- tool: the tool number (None for a row about the program, e.g. an
  unreadable CAM record)
- state: the setup state from the readiness logic, e.g. "set this job"
- severity: "ok", "warn" or "block", coloured like the rest of the GUI
- advisory: CAM tool record differences (machine/cam_tools.py), '' if none

The advisory column never changes a row's severity: that is the caller's
rule, and CAM records are advisory only.
"""

from __future__ import annotations

from typing import Iterable, NamedTuple, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS, TOUCH

OK, WARN, BLOCK = "ok", "warn", "block"
_SEVERITY_COLOR = {OK: "status_ok", WARN: "status_warning", BLOCK: "status_error"}
_SEVERITY_WORD = {OK: "OK", WARN: "Check", BLOCK: "Blocks Start"}


class ToolRow(NamedTuple):
    tool: Optional[int]
    state: str
    severity: str
    advisory: str = ""


class ProgramToolsTable(QWidget):
    """Tool | Status | State | CAM record. Read-only, one row per entry."""

    COLUMNS = ("Tool", "Status", "State", "CAM record")

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(TOUCH["row_height"])
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setWordWrap(True)
        hh = self.table.horizontalHeader()
        for c in range(len(self.COLUMNS)):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c == 3 else
                                    QHeaderView.ResizeToContents)
        lay.addWidget(self.table, 1)
        self.lbl_empty = QLabel("No program loaded.")
        self.lbl_empty.setStyleSheet(f"color: {COLORS['text_subtle']}; "
                                     f"font-size: {FONTS['small_size']}pt;")
        lay.addWidget(self.lbl_empty)
        self.rows: tuple = ()
        self.set_rows(())

    def set_rows(self, rows: Iterable, empty_text: str = "No program loaded.") -> None:
        """Show these rows; unchanged rows do not rebuild (safe to call each poll)."""
        rows = tuple(ToolRow(*r) for r in rows)
        if rows == self.rows and self.table.rowCount() == len(rows):
            self.lbl_empty.setText(empty_text)
            return
        self.rows = rows
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            color = QColor(COLORS[_SEVERITY_COLOR.get(row.severity, "status_info")])
            cells = (f"T{row.tool}" if row.tool is not None else "-",
                     _SEVERITY_WORD.get(row.severity, row.severity),
                     row.state, row.advisory)
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemIsEnabled)
                if c == 1:
                    item.setBackground(QBrush(color))
                    item.setForeground(QBrush(QColor(COLORS["text_primary"])))
                    item.setTextAlignment(Qt.AlignCenter)
                elif c == 3 and text:
                    item.setForeground(QBrush(QColor(COLORS["text_secondary"])))
                    item.setToolTip(text)
                self.table.setItem(r, c, item)
        self.table.resizeRowsToContents()
        self.lbl_empty.setText(empty_text)
        self.lbl_empty.setVisible(not rows)
