"""Edit tab: control-side G-code editor (PROJECT_PLAN "Programming and G-code
editing").

Keeps the Industry CAM editor architecture: GCodeEditor + GCodeHighlighter +
FindReplaceBar on the left of a splitter, preview on the right, toolbar on
top (widgets in editor_widgets.py). Mill rules added:

* Open, edit, undo/redo, Save, Save As, Reload, Find/Replace.
* Literal G-code: the display IN/MM selector never rewrites text.
* Any edit invalidates the previous preview and the controller approval.
* Loading into the controller is explicit ("Load to controller") and needs a
  saved file. A running, paused or stepping program is never replaced.
* The preview is a rough XY/XZ/YZ plot from machine/gcode_sim.py. It is not
  the LinuxCNC interpreter and cannot authorize motion.
"""

from __future__ import annotations

from math import isfinite
import os
import sys
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import pyqtgraph as pg
from PyQt5.QtCore import Qt, QSettings, QTimer, pyqtSignal
from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QLabel, QShortcut, QSizePolicy,
    QSplitter, QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS
from gui.components.hover_readout import attach_hover
from gui.components.views import ISO, PLANES, VIEWS, add_triad, project_all, set_view_axes
from gui.components.widgets import Chip, big_button
from gui.edit.editor_widgets import FindReplaceBar, GCodeEditor, GCodeHighlighter
from gui.start_gate import EditorStatus
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.gcode_sim import detect_initial_units, path_polyline, read_program
from machine.interface import CommandResult, MachineBackend, MachineSnapshot, OperatingMode
from gui.program_gate import Outcome, ProgramGate, stage_dir
from machine.program_check import ProgramCheck, check_program, find_rs274, live_params

ACTIVE = (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT)


def decode_text(data: bytes) -> str:
    """The text ``read_text_file`` would give for these bytes: UTF-8 (else
    Latin-1) with universal newlines, so CRLF files (Windows) compare equal."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_text_file(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        with open(path, encoding="latin-1") as f:
            return f.read()


class PreviewPlot(QWidget):
    """Rough toolpath preview in work coordinates, unit-aware axes."""

    def __init__(self, units: UnitState, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.units = units
        self._segments: list = []
        self._tool: Optional[tuple] = None
        self._tool_item = None
        self._hl_line: Optional[int] = None
        self._hl_items = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.plane = QComboBox()
        self.plane.addItems(list(VIEWS))
        self.plane.currentIndexChanged.connect(lambda _i: self.redraw())
        self.chip = Chip("No preview", "idle")
        row.addWidget(QLabel("Plane"))
        row.addWidget(self.plane)
        row.addWidget(self.chip, 1)
        lay.addLayout(row)
        self.plot = pg.PlotWidget(background=COLORS["graph_bg"])
        self.plot.showGrid(x=True, y=True, alpha=0.25)
        self.plot.setAspectLocked(True)
        attach_hover(self.plot, self._hover_text)
        lay.addWidget(self.plot, 1)
        self.ranges = QLabel()
        self.ranges.setWordWrap(True)
        self.ranges.setToolTip("Sampled work coordinates from the rough plot, including rapids "
                               "and the assumed starting point. Arc extrema can fall between "
                               "samples. Excludes cutter size and the live tool marker.")
        self._bounds = None
        self.incomplete = False
        lay.addWidget(self.ranges)
        self.origin_note = QLabel("Rough plot assumes work X0 Y0 Z0. "
                                  "Verify the actual approach separately. "
                                  "This plot cannot approve a run.")
        self.origin_note.setWordWrap(True)
        self.origin_note.setStyleSheet(
            f"color: {COLORS['text_subtle']}; font-size: {FONTS['small_size']}pt;")
        lay.addWidget(self.origin_note)
        units.changed.connect(lambda _u: self.redraw())

    def _hover_text(self, x: float, y: float) -> str:
        if self.plane.currentText() == ISO:
            return ""          # a screen point is a line in 3D: no single coordinate
        a, b = PLANES[self.plane.currentText()]
        n = 3 if self.units.is_metric else 4
        return f"{'XYZ'[a]} {x:.{n}f}  {'XYZ'[b]} {y:.{n}f} {self.units.suffix} work"

    def set_segments(self, segments: list, *, incomplete=False) -> None:
        """Segments are (kind, points) or (kind, points, source_line)."""
        self.incomplete = incomplete
        self._segments = segments
        self._bounds = None
        self.ranges.clear()
        if incomplete:
            self.ranges.setText("Partial preview - unsupported code. XYZ ranges unavailable.")
        if segments:
            low = [float("inf")] * 3
            high = [float("-inf")] * 3
            for segment in segments:
                for point in segment[1]:
                    if not all(isfinite(v) for v in point):
                        self.incomplete = True
                        self._segments = []
                        self.ranges.setText("Invalid coordinates. XYZ ranges unavailable.")
                        self.redraw()
                        return
                    for i, value in enumerate(point):
                        low[i] = min(low[i], value)
                        high[i] = max(high[i], value)
            if not incomplete and all(isfinite(v) for v in low):
                self._bounds = list(zip(low, high))
        self.redraw()

    def set_tool(self, pos_in: Optional[tuple]) -> None:
        """Live tool position (work coordinates, inches); None hides it."""
        # A full redraw already rebuilds the marker on plane or unit changes.
        if pos_in == self._tool:
            return
        self._tool = pos_in
        self._draw_tool()

    def set_highlight_line(self, line: Optional[int]) -> None:
        """Draw the moves of one source line on top (the block running now)."""
        self._hl_line = line
        self._draw_highlight()

    def redraw(self) -> None:
        self.plot.clear()
        self._tool_item = self._hl_items = None
        view = self.plane.currentText()
        a, b = PLANES.get(view, (0, 1))
        k = self.units.to_display(1.0)
        colors = {"rapid": COLORS["graph_rapid"], "feed": COLORS["graph_feed"],
                  "arc": COLORS["graph_arc"]}
        for seg in self._segments:
            kind, pts = seg[0], seg[1]
            pen = pg.mkPen(colors[kind], width=2,
                           style=Qt.DashLine if kind == "rapid" else Qt.SolidLine)
            self.plot.plot(*project_all(view, pts, k), pen=pen)
        if view == ISO and self._segments:
            span = max((hi - lo for lo, hi in self._bounds), default=1.0) if self._bounds else 1.0
            add_triad(self.plot, (0.0, 0.0, 0.0), max(span * 0.15, 0.1), k)   # at work zero
        self._draw_highlight()
        self._draw_tool()
        u = self.units.suffix
        if self._bounds:
            spans = "    ".join(f"{axis} {self.units.length(lo)} to {self.units.length(hi)}"
                                for axis, (lo, hi) in zip("XYZ", self._bounds))
            self.ranges.setText(f"Plotted work points ({u})    {spans}")
        set_view_axes(self.plot, view, f"{'XYZ'[a]} ({u})", f"{'XYZ'[b]} ({u})")

    def _draw_tool(self) -> None:
        if self._tool_item is not None:
            self.plot.removeItem(self._tool_item)
            self._tool_item = None
        if self._tool is None:
            return
        k = self.units.to_display(1.0)
        self._tool_item = pg.ScatterPlotItem(
            *project_all(self.plane.currentText(), [self._tool], k), size=12,
            brush=pg.mkBrush(COLORS["graph_tool_dot"]), pen=pg.mkPen(COLORS["text_primary"]))
        self.plot.addItem(self._tool_item)

    def _draw_highlight(self) -> None:
        for item in self._hl_items or ():
            self.plot.removeItem(item)
        self._hl_items = []
        if self._hl_line is None:
            return
        view = self.plane.currentText()
        k = self.units.to_display(1.0)
        pen = pg.mkPen(COLORS["graph_crosshair"], width=4)
        for seg in self._segments:
            if len(seg) > 2 and seg[2] == self._hl_line:
                pts = seg[1]
                self._hl_items.append(
                    self.plot.plot(*project_all(view, pts, k), pen=pen))

    def invalidate(self) -> None:
        self._bounds = None
        self.ranges.clear()
        if self._segments or self.incomplete:
            self.chip.set("Preview out of date: edited since preview", "warn")


class EditTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None, gate: Optional[ProgramGate] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.gate = gate or ProgramGate(backend)
        self.gate.on_result = self._on_gate_result
        self.units = units
        self.path: Optional[str] = None
        self._saved_text = ""
        self._saved_bytes = None
        self._loaded_path = ""
        self._loaded_revision = None
        self._loaded_text: Optional[str] = None
        self._preview_text: Optional[str] = None
        self._program_active = False
        self._snap: Optional[MachineSnapshot] = None
        # Interpreter check (machine/program_check.py), run off the GUI thread.
        self.checker = check_program
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ngc-check")
        self._checks_closed = False
        self._check_future = None
        self._check_text: Optional[str] = None
        self.last_check: Optional[ProgramCheck] = None
        self._check_timer = QTimer(self)
        self._check_timer.setInterval(100)
        self._check_timer.timeout.connect(self._collect_check)
        self._build()

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QWidget()
        bar.setStyleSheet(f"QWidget {{ background-color: {COLORS['bg_surface']}; }}")
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 4, 8, 4)
        self.buttons = {}
        for key, text, color in (("open", "Open", "btn_primary"), ("save", "Save", "btn_primary"),
                                 ("save_as", "Save As", "btn_primary"),
                                 ("reload", "Reload", "btn_primary"),
                                 ("undo", "Undo", "btn_primary"), ("redo", "Redo", "btn_primary"),
                                 ("find", "Find", "btn_primary"),
                                 ("preview", "Preview", "btn_generate"),
                                 ("check", "Check", "btn_generate"),
                                 ("load", "Load to controller", "tab_active"),
                                 ("cam", "Conversational", "btn_generate")):
            b = big_button(text, color)
            self.buttons[key] = b
            row.addWidget(b)
        row.addStretch(1)
        self.file_label = QLabel("untitled")
        self.file_label.setStyleSheet(f"color: {COLORS['text_subtle']};")
        # A long path must never widen the window past the lathe's 1920 px.
        self.file_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        row.addWidget(self.file_label)
        lay.addWidget(bar)

        status = QWidget()
        srow = QHBoxLayout(status)
        srow.setContentsMargins(8, 4, 8, 4)
        self.chip_saved = Chip("", "idle")
        self.chip_units = Chip("", "idle")
        self.chip_loaded = Chip("", "idle")
        self.chip_check = Chip("", "idle")
        self.chip_check.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        for c in (self.chip_saved, self.chip_units, self.chip_loaded):
            srow.addWidget(c)
        srow.addWidget(self.chip_check, 1)
        srow.addStretch(1)
        lay.addWidget(status)

        # Nonmodal so the operator can still use the rest of the window.
        self._replacement = None
        self.draft_bar = QWidget()
        choices = QHBoxLayout(self.draft_bar)
        choices.setContentsMargins(8, 4, 8, 4)
        self.draft_note = QLabel()
        self.draft_note.setTextFormat(Qt.PlainText)
        self.draft_note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.keep_draft = big_button("Keep editing", "btn_primary")
        self.discard_draft = big_button("Discard edits and open", "btn_danger")
        choices.addWidget(self.draft_note, 1)
        choices.addWidget(self.keep_draft)
        choices.addWidget(self.discard_draft)
        self.keep_draft.clicked.connect(self._cancel_replacement)
        self.discard_draft.clicked.connect(self._discard_and_open)
        self.draft_bar.hide()
        lay.addWidget(self.draft_bar)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.editor = GCodeEditor()
        self.find_bar = FindReplaceBar(self.editor, self)
        ll.addWidget(self.find_bar)
        ll.addWidget(self.editor, 1)
        self.highlighter = GCodeHighlighter(self.editor.document())
        split.addWidget(left)
        self.preview = PreviewPlot(self.units)
        split.addWidget(self.preview)
        # Save only the relative width. Never restore a file, units or a check.
        self.split = split
        split.setChildrenCollapsible(False)
        self._layout_settings = QSettings(QSettings.IniFormat, QSettings.UserScope,
                                          "Industry Mill 3040", "Layout", self)
        self._layout_settings.setFallbacksEnabled(False)
        try:
            share = int(self._layout_settings.value("editorPercent", 52))
        except (TypeError, ValueError, OverflowError):
            share = 52
        if not 20 <= share <= 80:
            share = 52
        split.setSizes([10 * share, 10 * (100 - share)])
        split.splitterMoved.connect(self._remember_split)
        lay.addWidget(split, 1)

        b = self.buttons
        b["open"].clicked.connect(self._open_dialog)
        b["save"].clicked.connect(self.save)
        b["save_as"].clicked.connect(self._save_as_dialog)
        b["reload"].clicked.connect(lambda: self._request_open(self.path))
        b["undo"].clicked.connect(self.editor.undo)
        b["redo"].clicked.connect(self.editor.redo)
        b["find"].clicked.connect(self.find_bar.show_bar)
        b["preview"].clicked.connect(self.build_preview)
        b["load"].clicked.connect(self.load_to_controller)
        b["check"].clicked.connect(self.start_check)
        b["cam"].clicked.connect(self._open_cam)
        b["cam"].setToolTip("Open Conversational Mill (start it, or bring it to the front). "
                            "Its programs come back here for review; nothing loads by itself.")
        b["check"].setToolTip("Run the program through LinuxCNC's own interpreter: errors with "
                              "their line, and travel against the soft limits")
        QShortcut(Qt.CTRL + Qt.Key_F, self).activated.connect(self.find_bar.show_bar)
        QShortcut(Qt.CTRL + Qt.Key_S, self).activated.connect(self.save)
        QShortcut(Qt.CTRL + Qt.Key_O, self).activated.connect(self._open_dialog)
        self.editor.textChanged.connect(self._on_text_changed)
        self._refresh()

    def _remember_split(self, _position: int, _index: int) -> None:
        left, right = self.split.sizes()
        if left and right:
            share = round(100 * left / (left + right))
            self._layout_settings.setValue("editorPercent", min(80, max(20, share)))

    # ------------------------------------------------------------ file ops
    def text(self) -> str:
        return self.editor.toPlainText()

    def set_text(self, text: str) -> None:
        self.editor.setPlainText(text)
        c = self.editor.textCursor()
        c.movePosition(QTextCursor.Start)
        self.editor.setTextCursor(c)

    def open_file(self, path: str) -> bool:
        try:
            data = Path(path).read_bytes()
            content = decode_text(data)
        except OSError as e:
            self.message.emit(f"Could not open {path}: {e}", "error")
            return False
        self._cancel_replacement()
        self.path = path
        self._saved_bytes = data
        self._saved_text = content
        self.set_text(content)
        self.editor.document().clearUndoRedoStacks()
        self._refresh()
        return True

    def save(self) -> bool:
        if not self.path:
            return self._save_as_dialog()
        return self.save_to(self.path)

    def save_to(self, path: str) -> bool:
        try:
            target = Path(path)
            current = self.path and os.path.abspath(path) == os.path.abspath(self.path)
            selected = self._snap.program_file if self._snap else None
            loaded = self.gate.loaded
            if (target.is_symlink() or Path(stage_dir()).resolve() in target.resolve().parents
                    or any(p and target.resolve() == Path(p).resolve()
                           for p in (selected, loaded.path if loaded else None))):
                raise OSError("Protected program or link. Save As a new file")
            # Qt normalizes line endings. Preserve the reviewed CAM revision
            # for unchanged Save and Save As, including legacy comment bytes.
            text = self.text()
            unchanged = self._saved_bytes is not None and text == self._saved_text
            data = self._saved_bytes if unchanged else text.replace("\n", os.linesep).encode("utf-8")
            if current:
                if not target.is_file() or target.read_bytes() != self._saved_bytes:
                    raise OSError("Source changed or removed. Save As a new file or reload")
                if not os.access(target, os.W_OK):
                    raise PermissionError("Read-only source. Save As a new file")
                if unchanged:
                    self._cancel_replacement()
                    self._refresh()
                    self.message.emit(f"Already saved: {target.name}", "ok")
                    return True
                out = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
                temp = Path(out.name)
                try:
                    with out:
                        out.write(data)
                    temp.chmod(target.stat().st_mode & 0o777)
                    if target.is_symlink() or target.read_bytes() != self._saved_bytes:
                        raise OSError("Source changed during save. Save As a new file")
                    os.replace(temp, target)
                finally:
                    temp.unlink(missing_ok=True)
            else:
                # Never truncate another job, even if it appeared after the dialog.
                with target.open("xb") as f:
                    f.write(data)
        except OSError as e:
            self.message.emit(f"Could not save {path}: {e}", "error")
            return False
        if self.path != path or self._saved_bytes != data:
            # Save As can change the source without a Qt textChanged event.
            self.gate.invalidate()
            self._check_text = None
            self.chip_check.setToolTip("")
        self._cancel_replacement()
        self.path = path
        self._saved_bytes = data
        self._saved_text = self.text()
        self._refresh()
        self.message.emit(f"Saved {os.path.basename(path)}", "ok")
        return True

    def _open_cam(self) -> None:
        link = getattr(self.window(), "cam_link", None)
        if link is None:
            self.message.emit("Conversational Mill link is off in this session", "warn")
            return
        self.message.emit(link.open_cam(), "info")

    def reload(self) -> None:
        if self.path and os.path.isfile(self.path):
            self.open_file(self.path)

    def _cancel_replacement(self) -> None:
        self._replacement = None
        self.draft_bar.hide()

    def _request_open(self, path: str) -> None:
        self._cancel_replacement()
        if not path:
            return
        if self.text() == self._saved_text:
            self.open_file(path)
            return
        self._replacement = path
        self.draft_note.setText(f"Unsaved edits. Keep editing to save a copy before opening {os.path.basename(path)}.")
        self.draft_note.setToolTip(path)
        self.draft_bar.show()

    def _discard_and_open(self) -> None:
        target = self._replacement
        self._cancel_replacement()
        if target:
            self.open_file(target)  # read successfully before replacing the buffer

    def _open_dialog(self) -> None:
        self._cancel_replacement()
        folder = ""
        filters = "G-code (*.ngc *.nc *.gcode *.tap);;All files (*)"
        if self.backend.mode is OperatingMode.OFFLINE and getattr(sys, "frozen", False):
            samples = Path(sys.executable).parent.parent / "Samples"
            if (samples / "SHA256SUMS").is_file():
                folder = str(Path(self.path).parent if self.path else samples)
                filters = "Offline programs (*.ngc *.nc *.gcode *.tap plate-*.txt);;" + filters
        path, _ = QFileDialog.getOpenFileName(self, "Open G-code", folder, filters)
        self._request_open(path)

    def _save_as_dialog(self) -> bool:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save G-code As", self.path or "", "G-code (*.ngc *.nc *.gcode *.tap)")
        return self.save_to(path) if path else False

    # ------------------------------------------------------------ preview
    def build_preview(self) -> None:
        text = self.text()
        blocks = read_program(text)
        segs = path_polyline(blocks)
        self.preview.set_segments(segs, incomplete=any(b.unsupported for b in blocks))
        self._preview_text = text
        if self.preview.incomplete:
            self.preview.chip.set("Incomplete preview", "warn")
        elif segs:
            self.preview.chip.set(f"Preview of current text: {len(segs)} moves", "ok")
        else:
            self.preview.chip.set("No motion found", "warn")

    def preview_current(self) -> bool:
        return self._preview_text is not None and self._preview_text == self.text()

    # ------------------------------------------------------------ check
    def close_checks(self) -> None:
        self._checks_closed = True
        self._check_timer.stop()
        self._check_future = None
        self._check_text = None
        self._pool.shutdown(wait=False, cancel_futures=True)

    def check_available(self) -> str:
        """'' when an interpreter check can run, else why not."""
        if self._checks_closed:
            return "display closed"
        if self.backend.controller_files() is None:
            return "Check needs LinuxCNC (SIM or LIVE mode, connected)"
        if self.checker is check_program and find_rs274() is None:
            return "Check needs LinuxCNC's rs274 on this computer"
        return ""

    def _check_args(self) -> tuple:
        s = self._snap
        tool = s.tool if s else 0
        tlo = bool(s and abs(s.offsets.tool_length_in) > 1e-12)
        return self.backend.controller_files(), tool, tlo, live_params(s.offsets if s else None)

    def check_now(self) -> Optional[ProgramCheck]:
        """Synchronous check of the editor text (tests, scripts)."""
        why = self.check_available()
        if why:
            self.chip_check.set(why, "idle")
            return None
        text = self.text()
        ini, tool, tlo, params = self._check_args()
        self._show_check(text, self.checker(text, ini, tool, tlo, params=params))
        return self.last_check

    def _matches_load(self) -> bool:
        loaded = self.gate.loaded
        return (loaded is not None and bool(self.path)
                and self._loaded_revision == (loaded.load, os.path.abspath(self.path), self._saved_bytes)
                and self.text() == self._loaded_text)

    def editor_is_loaded(self) -> bool:
        L = self.gate.loaded
        # Qt displays LF. Keep the exact staged bytes for hashing and checks.
        return (self._matches_load() and L.restart_preamble_lines == 0
                and self.text() == L.text.replace("\r\n", "\n")
                and self.gate.identity(self._snap) is not None)

    def start_check(self) -> None:
        """Check the loaded program (authorizes Start in SIM) when the editor
        shows exactly the loaded bytes; otherwise check the editor text for
        information only."""
        if self.gate.enforced and self.editor_is_loaded():
            why = self.gate.begin_check(self._snap)
            if why:
                self.chip_check.set(f"Check: {why}", "warn")
                self.message.emit(f"Check: {why}", "error")
                return
            self._check_text = self.text()
            self.chip_check.set("Checking the loaded program with LinuxCNC...", "info")
            self.buttons["check"].setEnabled(False)
            return
        why = self.check_available()
        if why:
            self.chip_check.set(why, "idle")
            self.message.emit(why, "error")
            return
        if self._check_future is not None:
            return
        text = self.text()
        ini, tool, tlo, params = self._check_args()
        self._check_text = text
        self._check_future = self._pool.submit(self.checker, text, ini, tool, tlo, params=params)
        self.chip_check.set("Checking with the LinuxCNC interpreter...", "info")
        self.buttons["check"].setEnabled(False)
        self._check_timer.start()

    def _collect_check(self) -> None:
        f = self._check_future
        if f is None or not f.done():
            return
        self._check_timer.stop()
        self._check_future = None
        try:
            res = f.result()
        except Exception as e:  # noqa: BLE001 - report, never crash the GUI
            res = ProgramCheck(True, ok=False, error=f"check failed: {e}")
        if self._check_text is not None:
            self._show_check(self._check_text, res)
        self._refresh()

    def _on_gate_result(self, outcome: Outcome) -> None:
        loaded = self.gate.loaded
        if loaded is not None and loaded.restart_preamble_lines:
            return                                  # a restart file: Run tab shows it
        res = outcome.check
        line = None
        if res is not None and not res.ok:
            line = res.error_line
        elif res is not None and res.limit_problems:
            line = res.limit_problems[0][1]
        elif outcome.subset is not None and not outcome.subset.ok:
            line = outcome.subset.line
        self.last_check = res
        self.chip_check.set("Loaded program: " + outcome.summary(),
                            "ok" if outcome.passed else "error")
        self.chip_check.setToolTip(outcome.summary())
        if line and self.editor_is_loaded():
            self.goto_line(line)
        self.message.emit(outcome.summary(), "ok" if outcome.passed else "error")
        self._refresh()

    def _show_check(self, text: str, res: ProgramCheck) -> None:
        self.last_check = res
        self._check_text = text
        kind = "ok" if res.passed else ("error" if res.available else "idle")
        note = f"  ({'; '.join(res.notes)})" if res.notes else ""
        info = "" if not self.gate.enforced else \
            "Editor text (not the loaded program, does not allow Start): "
        self.chip_check.set(info + res.summary() + note, kind)
        self.chip_check.setToolTip(res.summary() + note)
        line = res.error_line if not res.ok else (
            res.limit_problems[0][1] if res.limit_problems else None)
        if line:
            self.goto_line(line)
        self.message.emit(res.summary(), "ok" if res.passed else "error")

    def check_current(self) -> bool:
        """True when the last check passed for exactly the current text."""
        return (self.last_check is not None and self.last_check.passed
                and self._check_text == self.text())

    def goto_line(self, line: int) -> None:
        block = self.editor.document().findBlockByNumber(line - 1)
        if block.isValid():
            c = QTextCursor(block)
            c.select(QTextCursor.LineUnderCursor)
            self.editor.setTextCursor(c)
            self.editor.centerCursor()

    # ------------------------------------------------------------ controller
    def load_to_controller(self) -> Optional[CommandResult]:
        if self._program_active:
            self.message.emit("Program active: the running program is never replaced", "error")
            return None
        if not self.path or self.text() != self._saved_text:
            self.message.emit("Save the file before loading it into the controller", "error")
            return None
        try:
            with open(self.path, "rb") as f:
                data = f.read()
        except OSError as e:
            self.message.emit(f"Could not read {self.path}: {e}", "error")
            return None
        if data != self._saved_bytes or decode_text(data) != self._saved_text:
            self.message.emit("The file on disk differs from the editor: reload or Save As a new file",
                              "error")
            return None
        r = self.gate.load(data, self.path)
        if r.ok:
            self._loaded_path = self.gate.loaded.path
            self._loaded_text = self._saved_text
            self._loaded_revision = (self.gate.loaded.load, os.path.abspath(self.path), data)
            self.message.emit(f"Loaded {os.path.basename(self.path)} as snapshot "
                              f"{self.gate.loaded.digest[:8]} ({r.request_id})", "ok")
        else:
            self.message.emit(f"load_program: {r.status.value} - {r.reason}", "error")
        self._refresh()
        return r

    def editor_status(self) -> EditorStatus:
        loaded_dirty = not self._matches_load()
        return EditorStatus(
            loaded_path=self._loaded_path,
            dirty=bool(self._loaded_path) and loaded_dirty,
            preview_current=self.preview_current(),
            units_declared=detect_initial_units(self._loaded_text or "") is not None,
        )

    # ------------------------------------------------------------ updates
    def _on_text_changed(self) -> None:
        self._cancel_replacement()
        # Undo can restore the characters, never the previous review.
        self._preview_text = None
        self._check_text = None
        self.chip_check.setToolTip("")
        self.gate.invalidate()
        self.preview.invalidate()
        self._refresh()

    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._snap = s
        why = self.check_available()
        if why != getattr(self, "_check_why", None):
            self._check_why = why
            self._refresh()
        active = s.program_state in ACTIVE
        if active != self._program_active:
            self._program_active = active
            self._refresh()

    def _refresh(self) -> None:
        name = os.path.basename(self.path) if self.path else "untitled"
        self.file_label.setText(self.path or "untitled")
        self.file_label.setToolTip(self.path or "")
        unsaved = self.text() != self._saved_text
        self.chip_saved.set(f"{name}: unsaved changes" if unsaved else f"{name}: saved",
                            "warn" if unsaved else "ok")
        u = detect_initial_units(self.text())
        self.chip_units.set(f"Program units {u}" if u else "Units ambiguous: add G20 or G21",
                            "idle" if u else "warn")
        if not self._loaded_path:
            self.chip_loaded.set("Not loaded in controller", "idle")
        elif not self._matches_load():
            self.chip_loaded.set("Different source or edit: explicit load required", "warn")
        else:
            self.chip_loaded.set("Loaded in controller", "ok")
        self.buttons["load"].setEnabled(not self._program_active)
        why = self.check_available()
        self.buttons["check"].setEnabled(not why and self._check_future is None
                                         and not self.gate.checking)
        if why:
            self.buttons["check"].setToolTip(why)
        if self._check_future is None:
            if why and self.last_check is None:
                self.chip_check.set(why, "idle")
            elif self.last_check is not None and self._check_text != self.text():
                self.chip_check.set("Edited since the last check", "warn")
            elif self.last_check is None:
                self.chip_check.set("Not checked", "idle")
