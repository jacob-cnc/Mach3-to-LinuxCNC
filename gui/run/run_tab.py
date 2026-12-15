"""Run tab: the program the controller has loaded, followed while it runs.

Layout follows the lathe Run tab (Industry CAM ``gui/run_tab.py``): toolpath
preview on the left, G-code listing that tracks the executing line on the
right, controls underneath. Mill differences, by design:

* Cycle Start and Pause are the panel buttons (I10/I11). Start in idle is a
  request that the main window validates; there is no on-screen Start, so
  this tab cannot start motion.
* The listing and preview come from the file the CONTROLLER reports as
  loaded, not from the editor, so what you watch is what runs.
* Run from line is not built. It needs a mill resume plan (modal state,
  spindle, tool, Z clearance) and owner review first; the lathe version is
  turning-specific and is not imported.
"""

from __future__ import annotations

import os
from typing import Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtGui import QColor, QTextCursor
from PyQt5.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QTextEdit, QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS
from gui.components.widgets import Chip, Section, big_button, caption, value_label
from gui.edit.edit_tab import PreviewPlot, read_text_file
from gui.edit.editor_widgets import GCodeEditor
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.gcode_sim import detect_initial_units, line_segments, read_program
from machine.interface import CommandResult, MachineBackend, MachineSnapshot

# Above this many lines the listing is shown but no preview is built (the
# rough reader runs in the GUI thread).
PREVIEW_MAX_LINES = 50_000

STATE_CHIPS = {
    ProgramState.IDLE: ("Idle", "idle"),
    ProgramState.RUNNING: ("Running", "ok"),
    ProgramState.PAUSED: ("Paused: Start resumes", "warn"),
    ProgramState.STEP_WAIT: ("Single block: Start runs the next line", "warn"),
    ProgramState.FAULTED: ("Faulted", "error"),
    ProgramState.NOT_READY: ("Not ready", "idle"),
}
ACTIVE = (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT)


def format_elapsed(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class RunTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._file: str = ""
        self._line_count = 0
        self._line: Optional[int] = None
        self._run_started: Optional[float] = None
        self._elapsed = 0.0
        self._state: Optional[ProgramState] = None
        self._build()
        units.changed.connect(lambda _u: self._refresh_units())

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(12)

        prev = Section("Toolpath  (loaded program, work coordinates)")
        self.preview = PreviewPlot(self.units)
        prev.body.addWidget(self.preview, 1)
        root.addWidget(prev, 3)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._build_status())
        listing = Section("Program")
        self.listing = GCodeEditor()
        self.listing.setReadOnly(True)
        self.listing.setObjectName("runListing")
        listing.body.addWidget(self.listing, 1)
        right.addWidget(listing, 1)
        right.addWidget(self._build_controls())
        col = QWidget()
        col.setLayout(right)
        root.addWidget(col, 2)

    def _build_status(self) -> Section:
        sec = Section("Status")
        self.lbl_file = QLabel("No program loaded in the controller")
        self.lbl_file.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_file.setStyleSheet(f"color: {COLORS['text_primary']}; font-weight: bold;")
        sec.body.addWidget(self.lbl_file)
        self.chip_state = Chip("Not ready", "idle")
        sec.body.addWidget(self.chip_state)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        self.lbl_line = value_label("-")
        self.lbl_elapsed = value_label("-")
        self.lbl_units = value_label("-")
        self.lbl_feed = value_label("-")
        self.lbl_rpm = value_label("-")
        self.lbl_ovr = value_label("-")
        for i, (cap, lab) in enumerate((("Line", self.lbl_line), ("Run time", self.lbl_elapsed),
                                        ("Program units", self.lbl_units),
                                        ("Feed", self.lbl_feed), ("Spindle", self.lbl_rpm),
                                        ("Overrides F / S / R", self.lbl_ovr))):
            grid.addWidget(caption(cap), i // 2, (i % 2) * 2)
            grid.addWidget(lab, i // 2, (i % 2) * 2 + 1)
        sec.body.addLayout(grid)
        return sec

    def _build_controls(self) -> Section:
        sec = Section("Cycle  (Start and Pause are on the panel)")
        row = QHBoxLayout()
        self.btn_single = big_button("Single Block", checkable=True)
        self.btn_single.clicked.connect(lambda on: self._send(self.backend.set_single_block(on)))
        self.btn_abort = big_button("Abort", "btn_danger")
        self.btn_abort.clicked.connect(lambda: self._send(self.backend.abort()))
        self.btn_run_from = big_button("Run from line")
        self.btn_run_from.setEnabled(False)
        self.btn_run_from.setToolTip("Not built: a mill resume plan needs owner review first")
        for b in (self.btn_single, self.btn_abort, self.btn_run_from):
            row.addWidget(b)
        sec.body.addLayout(row)
        note = QLabel("Start in idle asks for a validated run from line one. Pause holds and "
                      "never resumes. With Single Block on, each Start runs one line.")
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

    # ------------------------------------------------------------ program
    def _load_listing(self, path: str) -> None:
        self._file = path
        self._line = None
        if not path:
            self.listing.setPlainText("")
            self.preview.set_segments([])
            self.preview.chip.set("No program loaded", "idle")
            self.lbl_file.setText("No program loaded in the controller")
            self.lbl_file.setToolTip("")
            self._line_count = 0
            self.lbl_units.setText("-")
            return
        self.lbl_file.setText(os.path.basename(path))
        self.lbl_file.setToolTip(path)
        try:
            text = read_text_file(path)
        except OSError as e:
            self.listing.setPlainText("")
            self.preview.set_segments([])
            self.preview.chip.set(f"Cannot read the loaded file: {e.strerror}", "error")
            self._line_count = 0
            return
        self.listing.setPlainText(text)
        lines = text.splitlines()
        self._line_count = len(lines)
        declared = detect_initial_units(text)
        self.lbl_units.setText(declared or "not declared")
        if self._line_count > PREVIEW_MAX_LINES:
            self.preview.set_segments([])
            self.preview.chip.set(f"No preview above {PREVIEW_MAX_LINES:,} lines", "warn")
            return
        segs = line_segments(read_program(text))
        self.preview.set_segments(segs)
        self.preview.chip.set(f"Loaded program: {len(segs)} moves (rough preview)",
                              "ok" if segs else "warn")

    def _show_line(self, line: Optional[int]) -> None:
        self._line = line
        sels = []
        if line and 1 <= line <= self.listing.blockCount():
            block = self.listing.document().findBlockByNumber(line - 1)
            cur = QTextCursor(block)
            sel = QTextEdit.ExtraSelection()
            color = QColor(COLORS["btn_primary"])
            color.setAlpha(110)
            sel.format.setBackground(color)
            sel.format.setProperty(sel.format.FullWidthSelection, True)
            sel.cursor = cur
            sels.append(sel)
            self.listing.setTextCursor(cur)
            self.listing.centerCursor()
        self.listing.setExtraSelections(sels)
        self.preview.set_highlight_line(line or None)

    # ------------------------------------------------------------ updates
    def update_snapshot(self, s: MachineSnapshot) -> None:
        if s.program_file != self._file:
            self._load_listing(s.program_file)
        state = s.program_state
        active = state in ACTIVE
        line = s.program_line if (active and s.program_line) else None
        if line != self._line:
            self._show_line(line)
        if active and self._run_started is None:
            self._run_started = s.timestamp
        if self._run_started is not None:
            self._elapsed = s.timestamp - self._run_started
            if not active:
                self._run_started = None
        self.lbl_elapsed.setText(format_elapsed(self._elapsed) if self._elapsed else "-")
        text, level = STATE_CHIPS.get(state, (state.value, "idle"))
        if not s.connected:
            text, level = f"No link: {s.fault_reason or 'not connected'}", "error"
        self.chip_state.set(text, level)
        self.lbl_line.setText(f"{line} of {self._line_count}" if line else
                              (f"- of {self._line_count}" if self._line_count else "-"))
        self._snap = s
        self._refresh_units()
        p = s.panel
        def pct(ch):
            return f"{ch.applied * 100:.0f}%" if ch.applied is not None else "--"
        self.lbl_ovr.setText(f"{pct(p.feed)} / {pct(p.spindle)} / {pct(p.rapid)}")
        self.lbl_rpm.setText(f"{s.spindle_rpm_cmd:.0f} rpm")
        self.btn_single.setChecked(s.single_block)
        self.btn_abort.setEnabled(s.connected)
        self.preview.set_tool(tuple(a.work_in for a in s.axes) if s.connected and s.axes
                              else None)
        self._state = state

    def _refresh_units(self) -> None:
        s = getattr(self, "_snap", None)
        if s is None:
            return
        self.lbl_feed.setText(self.units.feed(s.current_feed_in_min))
