"""Diagnostics: read-only I/O register view and the command log.

Every row of the master I/O register is shown by logical ID. Outputs and
motion signals are display-only: there is deliberately no widget that drives
a raw output. Commanded and measured quantities are separate columns.
Independent HAL inspection (halshow/halmeter) stays available outside the GUI.
"""

from __future__ import annotations

import time
from typing import Optional

from PyQt5.QtWidgets import (
    QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem, QWidget,
)

from gui.components.widgets import Section, caption
from machine.interface import CommandResult, MachineSnapshot
from machine.signals import REGISTER_REVISION, SIGNALS


def _fmt(v) -> str:
    if v is None:
        return "--"
    if isinstance(v, bool):
        return "ON" if v else "off"
    return str(v)


class DiagnosticsTab(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        root = QHBoxLayout(self)
        reg = Section(f"I/O register revision {REGISTER_REVISION} (read-only, logical IDs)")
        self.table = QTableWidget(len(SIGNALS), 6)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Function", "Dir", "Signal", "Commanded", "Measured / status"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._row = {}
        for r, s in enumerate(SIGNALS):
            self._row[s.id] = r
            for c, v in enumerate((s.id, s.function, s.direction.value, s.name, "", "")):
                self.table.setItem(r, c, QTableWidgetItem(v))
        reg.body.addWidget(self.table)
        reg.body.addWidget(caption("No physical pins are shown or assigned here. "
                                   "Unknown values read '--' and never count as permissive."))
        root.addWidget(reg, 3)

        log = Section("Command log (request ID, result)")
        self.log = QTableWidget(0, 5)
        self.log.setHorizontalHeaderLabels(["Time", "Request", "Command", "Result", "Detail"])
        self.log.verticalHeader().setVisible(False)
        self.log.setEditTriggers(QTableWidget.NoEditTriggers)
        self.log.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        log.body.addWidget(self.log)
        root.addWidget(log, 2)

    def add_command(self, res: CommandResult, args: str) -> None:
        r = self.log.rowCount()
        self.log.insertRow(r)
        detail = " ".join(x for x in (args, res.reason) if x)
        for c, v in enumerate((time.strftime("%H:%M:%S"), res.request_id, res.command,
                               res.status.value, detail)):
            self.log.setItem(r, c, QTableWidgetItem(v))
        self.log.scrollToBottom()

    def update_snapshot(self, s: MachineSnapshot) -> None:
        for sid, st in s.statuses.items():
            self._set(sid, "", st.describe())
        for sid, pr in s.probes.items():
            self._set(sid, "", "not installed" if not pr.present
                      else ("triggered" if pr.active else "present"))
        for sid, d in s.diagnostics.items():
            m = _fmt(d.measured)
            self._set(sid, f"{_fmt(d.commanded)} {d.units}".strip(), m)
        p = s.panel
        for i, sid in enumerate(("P00", "P01", "P02")):
            self._set(sid, "", f"{p.wheel_counts[i]} counts")
        self._set("P03", "", "--" if p.feed.requested is None else f"{p.feed.requested:.0%}")
        self._set("P04", "", "--" if p.spindle.requested is None else f"{p.spindle.requested:.0%}")
        self._set("P05", "", f"code {p.rapid_code}" + ("" if p.rapid.valid else " INVALID"))
        self._set("P06", "", "--" if p.knob_detent is None else f"detent {p.knob_detent}")
        self._set("I10", "", "pressed" if p.start_pressed else "released")
        self._set("I11", "", "pressed" if p.pause_pressed else "released")

    def _set(self, sid: str, commanded: str, measured: str) -> None:
        r = self._row.get(sid)
        if r is None:
            return
        self.table.item(r, 4).setText(commanded)
        self.table.item(r, 5).setText(measured)
