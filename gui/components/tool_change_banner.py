"""Manual tool change prompt, shown across every tab while LinuxCNC waits.

Visible only while the snapshot carries a tool_change_request. The operator
confirms once the tool is in the collet; Cancel aborts the M6. Confirm is
refused by the backend while the spindle is commanded on.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QWidget

from gui.colors import COLORS
from gui.components.widgets import big_button
from gui.unit_state import UnitState
from machine.interface import (
    CommandResult, MachineBackend, MachineSnapshot, tool_change_confirm_block_reason,
)


class ToolChangeBanner(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self.setObjectName("toolChangeBanner")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"#toolChangeBanner {{ background: {COLORS['status_warning']}; }}")
        label_style = (f"background: transparent; color: {COLORS['bg_base']}; "
                       f"font-weight: bold; border: none;")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)
        self.lbl = QLabel("")
        self.lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl.setStyleSheet(label_style + " font-size: 15pt;")
        self.lbl_block = QLabel("")
        self.lbl_block.setStyleSheet(label_style)
        self.lbl_block.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.btn_confirm = big_button("Tool is in: continue")
        self.btn_confirm.setMinimumWidth(240)
        self.btn_confirm.clicked.connect(self.confirm)
        self.btn_cancel = big_button("Cancel (abort)", "btn_danger")
        self.btn_cancel.setMinimumWidth(180)
        self.btn_cancel.clicked.connect(self.cancel)
        lay.addWidget(self.lbl, 3)
        lay.addWidget(self.lbl_block, 2)
        lay.addWidget(self.btn_confirm)
        lay.addWidget(self.btn_cancel)
        self.shown = None
        self.hide()

    def _send(self, r: CommandResult) -> CommandResult:
        self.message.emit(f"{r.command}: {r.status.value}" + (f" - {r.reason}" if r.reason else ""),
                          "ok" if r.ok else "error")
        return r

    def confirm(self) -> CommandResult:
        # Confirm the tool the operator was shown: if the request changed
        # underneath the prompt, the backend refuses (R14 review).
        return self._send(self.backend.confirm_tool_change(self.shown))

    def cancel(self) -> CommandResult:
        return self._send(self.backend.abort())

    def update_snapshot(self, s: MachineSnapshot) -> None:
        n = s.tool_change_request
        self.shown = n
        if n is None:
            self.hide()
            return
        tool = next((t for t in s.tools if t.number == n), None)
        detail = ""
        if tool:
            detail = (f"  •  {tool.comment + '  •  ' if tool.comment else ''}"
                      f"Ø {self.units.length(tool.diameter_in, sign=False)} {self.units.suffix}"
                      f"  •  length {self.units.length(tool.z_offset_in)} {self.units.suffix}")
        self.lbl.setText(f"TOOL CHANGE: insert T{n}{detail}")
        why = tool_change_confirm_block_reason(s)
        self.lbl_block.setText(why)
        self.btn_confirm.setEnabled(not why)
        self.show()
