"""Run tab: the program the controller has loaded, followed while it runs.

Layout follows the lathe Run tab (Industry CAM ``gui/run_tab.py``): toolpath
preview on the left, G-code listing that tracks the executing line on the
right, controls underneath. Mill differences, by design:

* Cycle Start and Pause are the panel buttons (I10/I11). Start in idle is a
  request that the main window validates; there is no on-screen Start, so
  this tab cannot start motion.
* The listing and preview come from the file the CONTROLLER reports as
  loaded, not from the editor, so what you watch is what runs.
* Run from line is a guided resume (machine/resume.py): the plan is shown
  for confirmation, written to a resume file and loaded; the operator then
  presses Start on the panel as for any run. The listing keeps showing the
  original program. The lathe version is turning-specific and not imported.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import math
import os
from threading import Event
from time import sleep
from pathlib import Path
from typing import Callable, Optional

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QTextCursor
from PyQt5.QtWidgets import (
    QApplication, QPushButton, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QLabel, QPlainTextEdit,
    QSizePolicy, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS
from gui.components.widgets import Chip, Section, big_button, caption, value_label
from gui.components.cycle_status import CabinetLamps, OverridePanel
from gui.edit.edit_tab import PreviewPlot, read_text_file
from gui.edit.editor_widgets import GCodeEditor
from gui.run.setup_panel import SetupPanel
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.gcode_sim import detect_initial_units, line_segments, read_program
from machine.interface import CommandResult, MachineBackend, MachineSnapshot, link_block_reason
from machine.program_subset import scan
from machine.resume import ResumeError, ResumePlan, plan_resume
from gui.start_gate import EditorStatus

# Above this many lines the listing is shown but no preview is built (the
# rough reader runs in the GUI thread).
PREVIEW_MAX_LINES = 50_000
RESUME_WORKER_BYTES = 8192
_resume_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="resume-review")


def _plan_source(text, line, tools, current_tool, tlo_active, enforced, checkpoint=None):
    """Pure review of captured inputs. No Qt objects or controller calls."""
    if enforced:
        source = scan(text, set(tools), checkpoint=checkpoint)
        if not source.ok:
            raise ResumeError("original program: " + source.summary())
    return plan_resume(text, line, tools, current_tool=current_tool, tlo_active=tlo_active,
                       checkpoint=checkpoint)

STATE_CHIPS = {
    ProgramState.IDLE: ("Idle", "idle"),
    ProgramState.RUNNING: ("Running", "ok"),
    ProgramState.PAUSED: ("Paused: Start resumes", "warn"),
    ProgramState.STEP_WAIT: ("Single block: Start runs the next line", "warn"),
    ProgramState.FAULTED: ("Faulted", "error"),
    ProgramState.NOT_READY: ("Not ready", "idle"),
}
ACTIVE = (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT)


def coolant_text(s: MachineSnapshot) -> str:
    """What the program asks for. Review D: both pumps are manual, so this is
    an operator prompt, never pump status."""
    codes = [c for c, on in (("M8 flood", s.flood_requested), ("M7 mist", s.mist_requested))
             if on]
    if not codes:
        return "No request (pumps are manual)"
    return f"Program asks for {' + '.join(codes)}: pumps are manual"


def format_elapsed(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class RunTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState, gate=None,
                 parent: Optional[QWidget] = None, job=None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        if gate is None:
            from gui.program_gate import ProgramGate
            gate = ProgramGate(backend)
        self.gate = gate
        self._own_job = job is None             # standalone tab (tests): observe it here
        if job is None:
            from gui.job_setup import JobSetup
            job = JobSetup(backend, gate, folder="")
        self.job = job
        self._file: str = ""
        self._line_count = 0
        self._line: Optional[int] = None
        self._run_started: Optional[float] = None
        self._elapsed = 0.0
        self._state: Optional[ProgramState] = None
        self._snap: Optional[MachineSnapshot] = None
        self._source_text = ""
        # Armed resume: (plan, resume file path, source path, source name). The operator
        # confirms through ``confirm`` (a dialog; tests replace it).
        self.resume: Optional[tuple] = None
        self._resume_original = b""
        self._review_closed = False
        self._confirm_key = None
        self._resume_ran = False
        self._check_when_loaded = False
        self._recheck_after_run = False   # MVP: next part needs no extra press
        self.confirm: Callable[[ResumePlan], bool] = self._confirm_dialog
        self._build()
        units.changed.connect(lambda _u: self._refresh_units(refresh_bounds=True))

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(12)

        prev = Section("Toolpath  (loaded program, work coordinates)")
        self.preview = PreviewPlot(self.units)
        prev.body.addWidget(self.preview, 1)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(prev, 1)
        self.setup_panel = SetupPanel(self.job, self.units)
        self.setup_panel.message.connect(self.message)
        left.addWidget(self.setup_panel)
        self.overrides = OverridePanel()
        self.ovr = self.overrides.ovr
        left.addWidget(self.overrides)
        lcol = QWidget()
        lcol.setLayout(left)
        root.addWidget(lcol, 3)

        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._build_status())
        listing = Section("Program")
        self.listing = GCodeEditor()
        self.listing.setReadOnly(True)
        self.listing.setObjectName("runListing")
        self.listing.cursorPositionChanged.connect(self._on_listing_click)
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
        file_row = QHBoxLayout()
        file_row.addWidget(self.lbl_file, 1)
        self.btn_digest = QPushButton("Copy SHA-256")
        self.btn_digest.setEnabled(False)
        self.btn_digest.clicked.connect(self._copy_digest)
        file_row.addWidget(self.btn_digest)
        sec.body.addLayout(file_row)
        self.chip_state = Chip("Not ready", "idle")
        sec.body.addWidget(self.chip_state)
        gate_row = QHBoxLayout()
        self.chip_gate = Chip("", "idle")
        self.chip_gate.setToolTip("SIM: a fresh Start needs a passing interpreter Check of the "
                                  "exact program bytes loaded, under the current setup")
        self._gate_hint = self.chip_gate.toolTip()
        gate_row.addWidget(self.chip_gate, 1)
        self.btn_check = big_button("Check")
        self.btn_check.setToolTip("Check the loaded program with the LinuxCNC interpreter")
        self.btn_check.clicked.connect(self.check_loaded)
        gate_row.addWidget(self.btn_check)
        sec.body.addLayout(gate_row)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        self.lbl_line = value_label("-")
        self.lbl_elapsed = value_label("-")
        self.lbl_units = value_label("-")
        self.lbl_units.setToolTip("First G20 or G21 declared before motion in the listed program.")
        self.lbl_controller_units = value_label("--")
        self.lbl_controller_units.setToolTip(
            "Interpreter units reported by the controller. Display units are independent.")
        self.lbl_feed = value_label("-")
        self.lbl_rpm = value_label("-")
        self.lbl_rpm.setToolTip("Commanded speed only. Actual spindle speed is not measured.")
        self.lbl_coolant = value_label("-")
        self.lbl_coolant.setToolTip("What the program asks for. Both coolant pumps are "
                                    "switched by hand; the controller does not run them "
                                    "and cannot see whether they are on.")
        for i, (cap, lab) in enumerate((("Line", self.lbl_line), ("Run time", self.lbl_elapsed),
                                        ("File units", self.lbl_units),
                                        ("Feed", self.lbl_feed), ("Spindle", self.lbl_rpm),
                                        ("Coolant", self.lbl_coolant),
                                        ("Controller units", self.lbl_controller_units))):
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
        for b in (self.btn_single, self.btn_abort):
            row.addWidget(b)
        sec.body.addLayout(row)
        self.cabinet = CabinetLamps()
        self.lamp_start, self.lamp_pause = self.cabinet.lamp_start, self.cabinet.lamp_pause
        sec.body.addWidget(self.cabinet)
        self.lbl_start_gate = caption("")
        self.lbl_start_gate.setObjectName("startGate")
        self.lbl_start_gate.setWordWrap(True)
        self.lbl_start_gate.hide()                   # shown with the first Start result
        sec.body.addWidget(self.lbl_start_gate)
        row2 = QHBoxLayout()
        row2.addWidget(caption("Resume at line"))
        self.spin_line = QSpinBox()
        self.spin_line.setRange(2, 2)
        self.spin_line.setToolTip("Click a line in the listing to pick it")
        row2.addWidget(self.spin_line)
        self.btn_run_from = big_button("Run from line")
        self.btn_run_from.setToolTip("Plan a guided resume; you confirm it, then press Start")
        self.btn_run_from.clicked.connect(self.request_resume)
        self.btn_cancel_resume = big_button("Cancel resume")
        self.btn_cancel_resume.clicked.connect(self.cancel_resume)
        row2.addWidget(self.btn_run_from, 1)
        row2.addWidget(self.btn_cancel_resume, 1)
        sec.body.addLayout(row2)
        self.chip_resume = Chip("", "idle")
        sec.body.addWidget(self.chip_resume)
        note = QLabel("Start in idle asks for a validated run from line one. Pause holds and "
                      "never resumes. With Single Block on, each Start runs one line.")
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {COLORS['text_subtle']}; font-size: {FONTS['small_size']}pt;")
        sec.body.addWidget(note)
        return sec

    def set_start_gate_text(self, text: str, level: str = "idle") -> None:
        """Result of the last panel Start press (accepted or why refused)."""
        color = {"error": COLORS["status_warning"], "ok": COLORS["status_ok"]}.get(
            level, COLORS["text_secondary"])
        self.lbl_start_gate.setStyleSheet(f"color: {color};")
        self.lbl_start_gate.setText(text)
        self.lbl_start_gate.setVisible(bool(text))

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
        self._source_text = ""
        self.lbl_units.setText("-")
        self.spin_line.setRange(2, 2)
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
        self.lbl_file.setText(self._source_name())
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
        self._source_text = text
        lines = text.splitlines()
        self._line_count = len(lines)
        self.spin_line.setRange(2, max(2, self._line_count))
        declared = detect_initial_units(text)
        self.lbl_units.setText(declared or "not declared")
        if self._line_count > PREVIEW_MAX_LINES:
            self.preview.set_segments([])
            self.preview.chip.set(f"No preview above {PREVIEW_MAX_LINES:,} lines", "warn")
            return
        blocks = read_program(text)
        segs = line_segments(blocks)
        self.preview.set_segments(segs, incomplete=any(b.unsupported for b in blocks))
        if self.preview.incomplete:
            self.preview.chip.set("Incomplete preview", "warn")
            return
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
            self._moving_cursor = True
            self.listing.setTextCursor(cur)
            self.listing.centerCursor()
            self._moving_cursor = False
        self.listing.setExtraSelections(sels)
        self.preview.set_highlight_line(line or None)

    # ------------------------------------------------------------ resume
    def _on_listing_click(self) -> None:
        if getattr(self, "_moving_cursor", False) or self._state in ACTIVE:
            return
        n = self.listing.textCursor().blockNumber() + 1
        if n >= 2:
            self.spin_line.setValue(n)

    def close_review(self) -> None:
        """Invalidate a nested progress or confirmation dialog before backend close."""
        self._review_closed = True
        self.cancel_confirmation()

    def cancel_confirmation(self):
        """Discard a pending review even if the old setup later reappears."""
        if self._confirm_key is not None:
            self._confirm_key = False

    def _resume_available(self, s) -> bool:
        if self._review_closed:
            return False
        loaded = self.gate.loaded
        return bool(s and not link_block_reason(s) and s.program_state is ProgramState.IDLE
                    and self.resume is None and self._source_text and loaded
                    and not loaded.restart_preamble_lines and s.program_file == self._file == loaded.path)

    def _resume_bytes(self):
        if not self._resume_available(self._snap):
            return None
        try:
            data = Path(self._file).read_bytes()
            text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except (OSError, UnicodeDecodeError):
            return None
        if text != self._source_text or hashlib.sha256(data).hexdigest() != self.gate.loaded.digest:
            return None
        return data

    def _wait_for_plan(self, inputs):
        progress = QDialog(self)
        progress.setWindowTitle("Run from line")
        layout = QVBoxLayout(progress)
        layout.addWidget(QLabel("Checking the original program and preparing the resume plan…"))
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        buttons.rejected.connect(progress.reject)
        layout.addWidget(buttons)
        timer = QTimer(progress)
        stopped = Event()
        future = None

        def checkpoint():
            # Yield the GIL to Qt and stop cancelled work between batches.
            sleep(.0005)
            if stopped.is_set():
                raise ResumeError("review cancelled")

        def check():
            nonlocal future
            if self._confirm_key is False:
                progress.reject()
            elif future is None:
                future = _resume_pool.submit(_plan_source, *inputs, checkpoint)
            elif future.done():
                progress.accept()

        timer.timeout.connect(check)
        timer.start(25)
        try:
            if progress.exec_() != QDialog.Accepted or future is None or not future.done():
                if self._confirm_key is False:
                    raise ResumeError("program or setup changed during review")
                raise ResumeError("review cancelled")
            return future.result()
        finally:
            timer.stop()
            stopped.set()
            if future is not None:
                future.cancel()
            progress.deleteLater()

    def request_resume(self) -> Optional[ResumePlan]:
        if self._review_closed or self._confirm_key is not None:
            return None
        s = self._snap
        data = self._resume_bytes()
        if data is not None and self.gate.enforced:
            from gui.program_gate import tool_review_problem
            problem = tool_review_problem(s)
            if problem:
                self.chip_resume.set(f"Cannot resume: {problem}", "error")
                self.message.emit(f"Run from line refused: {problem}", "error")
                return None
        if data is None:
            self.message.emit("Run from line: require fresh idle status and the original "
                              "loaded snapshot. Reload the reviewed program.", "error")
            return None
        key = self.gate.identity(s)
        line = self.spin_line.value()
        inputs = (self._source_text, line, {t.number: t for t in s.tools}, s.tool,
                  abs(s.offsets.tool_length_in) > 1e-12, self.gate.enforced)
        # Both dialogs process controller updates. Keep Start blocked throughout.
        self._confirm_key = key
        try:
            try:
                plan = (self._wait_for_plan(inputs) if len(data) >= RESUME_WORKER_BYTES
                        else _plan_source(*inputs))
                if (self._confirm_key != key or self.spin_line.value() != line
                        or self._resume_bytes() != data or self.gate.identity(self._snap) != key):
                    raise ResumeError("program or setup changed during review")
            except Exception as exc:
                why = str(exc) if isinstance(exc, ResumeError) else "program review failed"
                self.chip_resume.set(f"Cannot resume: {why}", "error")
                self.message.emit(f"Run from line refused: {why}", "error")
                return None
            accepted = self.confirm(plan)
            unchanged = self._confirm_key == key and self.spin_line.value() == line
        finally:
            self._confirm_key = None
        if not accepted:
            self.chip_resume.set("Resume not armed", "idle")
            return None
        if (not unchanged or self._resume_bytes() != data
                or self.gate.identity(self._snap) != key):
            self.chip_resume.set("Program or setup changed: review again", "error")
            return None
        stem = os.path.splitext(self._source_name())[0]
        source_path, source_name = self._file, self._source_name()
        r = self._send(self.gate.load(plan.text.encode("utf-8"),
                                      f"{stem}-resume-L{plan.line}.ngc",
                                      restart_preamble_lines=plan.header_lines))
        if not r.ok:
            return None
        self._resume_original = data
        self.resume = (plan, self.gate.loaded.path, source_path, source_name)
        self._resume_ran = False
        self.chip_resume.set(f"Resume armed at line {plan.line}: press Start on the panel",
                             "warn")
        # Check as soon as the controller reports the resume file loaded.
        self._check_when_loaded = self.gate.enforced
        return plan

    def _can_cancel(self, s) -> bool:
        return bool(self.resume and s and not link_block_reason(s) and s.program_state not in ACTIVE
                    and self.gate.loaded and self.gate.loaded.path == s.program_file == self.resume[1])

    def cancel_resume(self) -> None:
        if not self._can_cancel(self._snap):
            return
        _plan, _path, _source, name = self.resume
        self.resume = None
        self.chip_resume.set("Resume cancelled", "idle")
        self._check_when_loaded = False
        self.gate.invalidate()
        if not self._send(self.gate.load(self._resume_original, name)).ok:
            self.chip_resume.set("Restore failed: reload the original program", "error")
        self._resume_original = b""

    def _source_name(self) -> str:
        if self.resume is not None and self._file == self.resume[2]:
            return self.resume[3]
        L = self.gate.loaded
        if L is not None and L.path == self._file:
            return L.name
        return os.path.basename(self._file)

    def check_loaded(self) -> str:
        """Check the program the controller holds (through the gate)."""
        why = self.gate.begin_check(self._snap) if self._snap is not None else "no data"
        if why:
            self.message.emit(f"Check: {why}", "error")
        return why

    @property
    def reviewing_resume(self) -> bool:
        # False marks a revoked confirmation that is still on screen.
        return self._confirm_key is not None

    def resume_editor_status(self, s: MachineSnapshot) -> Optional[EditorStatus]:
        """Start-gate status for an armed resume file, else None."""
        if self.resume is not None and s.program_file == self.resume[1]:
            return EditorStatus(loaded_path=self.resume[1], dirty=False,
                                preview_current=True, units_declared=True)
        return None

    def _confirm_dialog(self, plan: ResumePlan) -> bool:
        return self.build_confirm_dialog(plan).exec_() == QDialog.Accepted

    def build_confirm_dialog(self, plan: ResumePlan) -> QDialog:
        dlg = QDialog(self)
        dlg.setWindowTitle("Confirm run from line")
        lay = QVBoxLayout(dlg)
        for line in plan.summary:
            lab = QLabel("•  " + line)
            lab.setWordWrap(True)
            lay.addWidget(lab)
        lay.addWidget(caption("Preamble that runs first:"))
        pre = QPlainTextEdit("\n".join(plan.preamble))
        pre.setReadOnly(True)
        lay.addWidget(pre)
        lay.addWidget(caption("Check the part and the tool before arming. Nothing moves "
                              "until you press Start on the panel."))
        buttons = QDialogButtonBox()
        arm = buttons.addButton("Arm resume", QDialogButtonBox.AcceptRole)
        cancel = buttons.addButton("Cancel", QDialogButtonBox.RejectRole)
        # Return from the line picker must never implicitly arm a new plan.
        arm.setAutoDefault(False)
        cancel.setDefault(True)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)
        dlg.resize(900, 520)
        return dlg

    # ------------------------------------------------------------ updates
    def _selected_revision(self, s):
        loaded = self.gate.loaded if self.gate else None
        if s is None or link_block_reason(s) or not loaded or s.program_file != loaded.path:
            return None
        return loaded

    def _copy_digest(self):
        loaded = self._selected_revision(self._snap)
        if loaded is None:
            return
        QApplication.clipboard().setText(loaded.digest)
        self.message.emit(f"Copied staged SHA-256 for load #{loaded.load}", "info")

    def update_snapshot(self, s: MachineSnapshot) -> None:
        if self._own_job:
            self.job.observe(s)
        self.setup_panel.update_snapshot(s)
        selected = self._selected_revision(s)
        restart = selected and selected.restart_preamble_lines
        self.btn_digest.setEnabled(selected is not None)
        self.btn_digest.setText("Copy resume SHA-256" if restart else "Copy SHA-256")
        self.btn_digest.setToolTip(
            f"Staged bytes at load #{selected.load} (not a new file check)\n{selected.digest}"
            if selected else "Waiting for a fresh match to a staged program")
        if self._confirm_key is not None and (
                not self._resume_available(s) or self.gate.identity(s) != self._confirm_key):
            self._confirm_key = False  # a later return to the same setup cannot revive it
        resumed = self.resume is not None and s.program_file == self.resume[1]
        if self.resume is not None and not resumed:
            self.resume = None                      # another program was loaded
            self._resume_original = b""
            self._check_when_loaded = False
            self.chip_resume.set("", "idle")
        listing_file = self.resume[2] if resumed else s.program_file
        if listing_file != self._file:
            self._load_listing(listing_file)
        state = s.program_state
        active = state in ACTIVE
        if (self._state in ACTIVE and not active and not resumed and self.gate.enforced
                and self.gate.loaded is not None and s.program_file == self.gate.loaded.path):
            # The end of a run revokes its pass (the setup may have moved).
            # Re-check the same bytes automatically once the machine is at
            # rest, so running the next part needs only Cycle Start.
            self._recheck_after_run = True
        if resumed and self._state in ACTIVE and not active:
            self.chip_resume.set("Resume finished: load the program again for a full run",
                                 "idle")
        line = s.program_line if (active and s.program_line) else None
        if line is not None and resumed:
            line = self.resume[0].source_line(line)
        if resumed and active:
            self._resume_ran = True
        elif resumed and not self._resume_ran:
            line = self.resume[0].line              # armed: show where it will pick up
        blocked = link_block_reason(s)
        self.lbl_controller_units.setText(
            s.program_units if not blocked and s.program_units in ("G20", "G21") else "--")
        if blocked:
            line = None
        if line != self._line:
            self._show_line(line)
        # An outage can hide a finish or even another start. Only time
        # transitions witnessed from a fresh inactive snapshot.
        if blocked:
            self._run_started = None
            self._elapsed = None
        elif active and self._run_started is None:
            if self._snap is not None and not link_block_reason(self._snap) and self._state not in ACTIVE:
                self._run_started = s.timestamp
            else:
                self._elapsed = None
        if self._run_started is not None:
            self._elapsed = s.timestamp - self._run_started
            if not active:
                self._run_started = None
        self._snap = s
        self._refresh_units()
        self.chip_resume.setVisible(not blocked)
        if blocked:
            reason = blocked if s.connected else f"No link: {s.fault_reason or blocked}"
            self.chip_state.set(reason, "error")
            for label in (self.lbl_elapsed, self.lbl_line, self.lbl_rpm):
                label.setText("--")
            self.lbl_coolant.setText("Request unavailable (pumps are manual)")
        else:
            self.lbl_elapsed.setText("--" if self._elapsed is None else
                                     format_elapsed(self._elapsed) if self._elapsed else "-")
            self.chip_state.set(*STATE_CHIPS.get(state, (state.value, "idle")))
            self.lbl_line.setText(f"{line} of {self._line_count}" if line else
                                  (f"- of {self._line_count}" if self._line_count else "-"))
            self.lbl_rpm.setText(f"{s.spindle_rpm_cmd:.0f} rpm cmd")
            self.lbl_coolant.setText(coolant_text(s))
        self.overrides.update_snapshot(s, link_block_reason(s))
        self.cabinet.update_snapshot(s, link_block_reason(s))
        self.btn_single.setEnabled(not blocked)
        self.btn_single.setChecked(not blocked and s.single_block)
        self.btn_abort.setEnabled(s.connected)
        self.btn_run_from.setEnabled(self._resume_available(s))
        self.btn_cancel_resume.setEnabled(self._can_cancel(s))
        if self._check_when_loaded and resumed and not self.gate.check_block_reason(s):
            self._check_when_loaded = False
            self.check_loaded()
        elif (self._recheck_after_run and not active and s.at_rest and self.gate.passed is None
              and not self.gate.checking and not self.gate.check_block_reason(s)):
            self._recheck_after_run = False
            self.check_loaded()
        text, kind = self.gate.status(s)
        self.chip_gate.set(text, kind)
        # A refusal is history once the gate passes: don't leave it reading as current.
        if (kind == "ok" and self.lbl_start_gate.text().startswith("Start refused")
                and getattr(self, "_last_gate_kind", None) != "ok"):
            self.set_start_gate_text("")
        self._last_gate_kind = kind
        self._refresh_bounds(kind)
        self.btn_check.setVisible(self.gate.enforced)
        self.btn_check.setEnabled(not self.gate.checking
                                  and not self.gate.check_block_reason(s))
        self.preview.set_tool(tuple(a.work_in for a in s.axes) if not blocked and s.axes
                              else None)
        self._state = state

    def _refresh_bounds(self, kind):
        s = self._snap
        outcome = self.gate.outcome
        loaded = self.gate.loaded
        hint = self._gate_hint
        if (kind == "ok" and not link_block_reason(s) and loaded is not None
                and loaded.path == s.program_file and outcome and outcome.passed
                and not outcome.check.extents.empty):
            ext = outcome.check.extents
            rows = [f"Checked machine bounds ({self.units.suffix}), snapshot {loaded.digest[:8]}",
                    "Lines refer to the staged file. Fixture clearance is unchecked."]
            for i, axis in enumerate("XYZ"):
                low, high = ext.lo[i], ext.hi[i]
                if not (math.isfinite(low) and math.isfinite(high)):
                    rows.append(f"{axis}  no measured range")
                    continue
                a, b = ext.lines[i]
                start = "start pose" if a == 0 else f"L{a}"
                end = "start pose" if b == 0 else f"L{b}"
                rows.append(f"{axis}  {self.units.length(low)} ({start}) to "
                            f"{self.units.length(high)} ({end})")
            pose = getattr(outcome.check, "start_machine", None)
            if pose is not None and outcome.check.first_moves:
                def xyz(point):
                    return "  ".join(a + self.units.length(v) for a, v in zip("XYZ", point))

                labels = {"STRAIGHT_TRAVERSE": "rapid", "STRAIGHT_FEED": "feed",
                          "ARC_FEED": "arc", "STRAIGHT_PROBE": "probe"}
                rows.append("First machine endpoints at Check (not a clearance check)")
                rows.append("Start  " + xyz(pose))
                for number, motion, point in outcome.check.first_moves:
                    rows.append(f"L{number} {labels.get(motion, motion)}  {xyz(point)}")
            hint += "\n\n" + "\n".join(rows)
        self.chip_gate.setToolTip(hint)

    def _refresh_units(self, refresh_bounds=False) -> None:
        s = getattr(self, "_snap", None)
        if s is None:
            return
        if refresh_bounds:
            self._refresh_bounds(self.gate.status(s)[1])
        self.lbl_feed.setText("--" if link_block_reason(s) else self.units.feed(s.current_feed_in_min))
