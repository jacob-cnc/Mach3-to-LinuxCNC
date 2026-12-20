"""Run tab: job setup (tools and work offsets the program needs) and dry run.

Shows ``JobSetup`` (gui/job_setup.py); it holds no rules of its own. Rows
come from machine/readiness.py; the CAM record column is advisory text from
machine/cam_tools.py and never changes whether a row blocks.

Operator actions here: confirm an unrecorded or changed row at its current
value, set the Z lift, arm and end the dry run, restore lifted offsets.
None of them moves an axis; arming and restoring write work offsets.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QTableWidget,
                             QTableWidgetItem)

from gui.colors import COLORS, TOUCH
from gui.components.widgets import Chip, LengthEntry, Section, big_button, caption
from gui.unit_state import UnitState
from machine.cam_tools import advisory_text, compare, parse_cam_tools
from machine.interface import DRY_RUN_LIFT_DEFAULT_IN, MachineSnapshot
from machine.readiness import CONFIRMABLE, State

_STATE_COLOR = {State.SET: "status_ok", State.CONFIRMED: "status_ok",
                State.PENDING: "status_warning"}


class SetupPanel(Section):
    message = pyqtSignal(str, str)
    COLUMNS = ("Item", "State", "Detail", "CAM record")

    def __init__(self, job, units: UnitState) -> None:
        super().__init__("Job setup and dry run", collapsible=True)
        self.job = job
        self.units = units
        self._cam = None                  # (load key, parsed CAM records)
        self._rows_key = None
        self.chip = Chip("", "idle")
        self.chip.setWordWrap(True)
        self.body.addWidget(self.chip)
        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setObjectName("setupTable")
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(TOUCH["row_height"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hh = self.table.horizontalHeader()
        for c in (0, 1):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setMinimumHeight(4 * TOUCH["row_height"])
        self.table.itemSelectionChanged.connect(self._controls)
        self.body.addWidget(self.table, 1)

        row = QHBoxLayout()
        self.btn_confirm = big_button("Confirm selected")
        self.btn_confirm.setToolTip("Accept this value for this load without re-measuring. "
                                    "Any later change to it clears the confirmation.")
        self.btn_confirm.clicked.connect(self.confirm_selected)
        row.addWidget(self.btn_confirm)
        row.addWidget(caption("Z lift"))
        self.lift = LengthEntry(units, DRY_RUN_LIFT_DEFAULT_IN)
        self.lift.setToolTip("Dry run raises Z of every work system the program uses by this "
                             "much, and restores it afterwards")
        row.addWidget(self.lift)
        self.btn_arm = big_button("Arm dry run")
        self.btn_arm.clicked.connect(self.arm)
        self.btn_end = big_button("End dry run")
        self.btn_end.clicked.connect(self.end)
        row.addWidget(self.btn_arm)
        row.addWidget(self.btn_end)
        self.body.addLayout(row)
        self._snap: Optional[MachineSnapshot] = None
        self._controls()

    # -- actions --------------------------------------------------------
    def _say(self, why: str, done: str) -> str:
        self.message.emit(why or done, "error" if why else "info")
        if self._snap is not None:
            self.update_snapshot(self._snap)
        return why

    def selected_key(self) -> str:
        items = self.table.selectedItems()
        return items[0].data(Qt.UserRole) if items else ""

    def confirm_selected(self) -> str:
        key = self.selected_key()
        if not key:
            return self._say("select a row first", "")
        return self._say(self.job.confirm(key), f"{key} confirmed for this load")

    def arm(self) -> str:
        lift = self.lift.value_in() or 0.0
        why = self.job.arm_dry_run(lift)
        return self._say(f"Dry run not armed: {why}" if why else "",
                         f"Dry run armed: Z lifted {self.units.length(lift)}, spindle off. "
                         f"Press Check, then Start on the panel.")

    def end(self) -> str:
        why = self.job.end_dry_run()
        return self._say(f"Dry run end: {why}" if why else "",
                         "Dry run ending: original work offsets are being restored")

    # -- display --------------------------------------------------------
    def _advisories(self) -> dict:
        loaded = self.job.gate.loaded
        if loaded is None or self._snap is None:
            return {}
        key = (loaded.load, loaded.digest)
        if self._cam is None or self._cam[0] != key:
            self._cam = (key, parse_cam_tools(loaded.text))
        diffs = compare(self._cam[1], self._snap.tools)
        return {n: advisory_text(diffs, n) for n in self.job.requirements.tools}

    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._snap = s
        text, kind = self.job.status(s)
        self.chip.set(text, kind)
        self.chip.setVisible(bool(text))
        advice = self._advisories()
        rows = [(r.key, r.label, r.state, r.detail,
                 advice.get(int(r.key[1:]), "") if r.key.startswith("T") else "")
                for r in self.job.readiness.rows]
        if rows != self._rows_key:
            self._rows_key = rows
            self._fill(rows)
        self._controls()

    def _fill(self, rows) -> None:
        keep = self.selected_key()
        self.table.setRowCount(len(rows))
        for i, (key, label, state, detail, cam) in enumerate(rows):
            color = COLORS[_STATE_COLOR.get(state, "status_error")]
            for c, text in enumerate((label, state.value, detail, cam)):
                item = QTableWidgetItem(text)
                item.setData(Qt.UserRole, key)
                if c == 1:
                    item.setForeground(QBrush(QColor(color)))
                self.table.setItem(i, c, item)
            if key == keep:
                self.table.selectRow(i)

    def _controls(self) -> None:
        job = self.job
        key = self.selected_key()
        row = next((r for r in job.readiness.rows if r.key == key), None)
        self.btn_confirm.setEnabled(row is not None and row.state in CONFIRMABLE)
        self.btn_arm.setEnabled(not job.dry_run.armed and job.gate.loaded is not None)
        self.btn_end.setEnabled(job.dry_run.armed and not job.dry_run.unknown)
        self.btn_end.setText("Restore offsets" if job.dry_run.restoring else "End dry run")
        self.lift.setEnabled(not job.dry_run.armed)

