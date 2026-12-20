"""Mill GUI main window.

Layout from Industry CAM / the mill prototype: status ribbon on top, tab
widget below, messages in the tab row. One QTimer polls the backend and
hands the same snapshot to every page, so no page polls on its own.

Carried over: dark palette, ribbon-plus-tabs shell, 1920x1080 live screen
target, software E-stop (does not replace the hardwired chain). Replaced:
backend auto-selection (now explicit), lathe tabs and cycle-button polling.
"""

from __future__ import annotations

from html import escape
import logging
from typing import Optional

import os
import sys

from PyQt5.QtCore import QEvent, QPoint, Qt, QTimer
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import (
    QApplication, QLabel, QMainWindow, QPushButton, QTabWidget, QVBoxLayout, QWidget,
)

from gui.fonts import load_bundled_fonts
from gui import inspect_overlay, keyboard
from gui.run.run_tab import RunTab
from gui.job_setup import JobSetup
from gui.program_gate import ProgramGate
from gui.help.help_tab import HelpTab
from gui.components.tool_change_banner import ToolChangeBanner
from gui.tools.tools_tab import ToolsTab
from gui.offsets.offsets_tab import OffsetsTab
from gui.probing.probing_tab import ProbingTab
from gui.colors import COLORS, STYLESHEET
from gui.components.status_ribbon import StatusRibbon
from gui.edit.edit_tab import EditTab
from gui.manual.manual_tab import ManualTab
from gui.placeholders import placeholder
from gui.setup.diagnostics_tab import DiagnosticsTab
from gui.start_gate import validate_start
from gui.unit_state import UnitState
from machine.interface import Freshness, MachineBackend, OperatingMode, PowerState
from machine.units import DisplayUnits

logger = logging.getLogger(__name__)

APP_NAME = "Industry Mill 3040"
POLL_MS = 50
# Same display as the lathe GUI (Industry CAM gui/main_window.py, ff97050):
# 15.6" FHD panel, 1920x1080 (16:9), Linux/X11 at 96 DPI, window maximized.
LIVE_SCREEN_SIZE = (1920, 1080)
LATHE_DPI = 96
TAB_ORDER = ("Manual", "Run", "Edit", "Tools", "Offsets", "Probing", "Diagnostics", "Help")


class MainWindow(QMainWindow):
    def __init__(self, backend: MachineBackend, start_timer: bool = True,
                 parent: Optional[QWidget] = None, cam_link: bool = False) -> None:
        super().__init__(parent)
        load_bundled_fonts()                           # same metrics on every platform
        self.backend = backend
        self.units = UnitState(DisplayUnits.INCH)     # every session starts in inches
        self._last_request_seen = None
        self.setWindowTitle(f"{APP_NAME} — {backend.mode.value.upper()}")
        self.resize(*LIVE_SCREEN_SIZE)

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.ribbon = StatusRibbon(backend.mode, self.units)
        lay.addWidget(self.ribbon)
        self._display_failed = False
        self._retry_display = False
        self.display_warning = QLabel("Display update failed. Readings may be stale. "
                                      "Machine may still be running. Esc requests abort.")
        self.display_warning.setStyleSheet("background: #831d16; color: white; padding: 6px")
        self.display_abort = QPushButton("Request Abort")
        self.display_abort.clicked.connect(lambda: self._show(self.backend.abort()))
        self.restore_display = QPushButton("Acknowledge and refresh display")
        self.restore_display.clicked.connect(self._request_refresh)
        for widget in (self.display_warning, self.display_abort, self.restore_display):
            lay.addWidget(widget)
            widget.hide()
        self.dry_run_band = QLabel("")
        self.dry_run_band.setObjectName("dryRunBand")
        self.dry_run_band.setAlignment(Qt.AlignCenter)
        self.dry_run_band.setStyleSheet("background: #831d16; color: white; padding: 6px;"
                                        " font-weight: bold;")
        self.dry_run_band.hide()
        lay.addWidget(self.dry_run_band)
        self.tool_change = ToolChangeBanner(backend, self.units)
        lay.addWidget(self.tool_change)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        # Messages sit in the empty right side of the tab row, as on the lathe,
        # so they cost no vertical space on the 1080-line screen.
        self.message_label = QLabel("", self.tabs)
        self.message_label.setTextFormat(Qt.PlainText)
        self.message_label.setObjectName("messageLine")
        self._style_message(COLORS["text_secondary"])
        self.tabs.installEventFilter(self)
        self.tabs.tabBar().installEventFilter(self)
        sim_panel = None
        if backend.mode is OperatingMode.OFFLINE:
            from gui.manual.sim_panel import SimPanel   # offline only, by design
            sim_panel = SimPanel(backend)
        self.sim_panel = sim_panel
        self._link_caption = False
        self.manual = ManualTab(backend, self.units, sim_panel)
        # P4.7: loads go through snapshots; a fresh Start in SIM needs a pass.
        self.gate = ProgramGate(backend)
        # Dry-run readiness (docs/dry-run-design.md): setup records, readiness
        # and the air-cut mode. The only way a LIVE Start is allowed.
        self.job = JobSetup(backend, self.gate)
        self.gate.setup_start_reason = self.job.start_block_reason
        self.gate.setup_check_reason = self.job.check_block_reason
        self.edit = EditTab(backend, self.units, gate=self.gate)
        self.run = RunTab(backend, self.units, gate=self.gate, job=self.job)
        self.tools = ToolsTab(backend, self.units)
        self.offsets = OffsetsTab(backend, self.units)
        self.probing = ProbingTab(backend, self.units)
        self.help = HelpTab()
        self.diagnostics = DiagnosticsTab(units=self.units, backend=backend)
        pages = {"Manual": self.manual, "Run": self.run, "Edit": self.edit,
                 "Tools": self.tools, "Offsets": self.offsets, "Probing": self.probing, "Help": self.help, "Diagnostics": self.diagnostics}
        for title in TAB_ORDER:
            self.tabs.addTab(pages.get(title) or placeholder(title), title)
        lay.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

        self.ribbon.estop_clicked.connect(lambda: self._show(backend.estop()))
        self.ribbon.reset_clicked.connect(lambda: self._show(backend.estop_reset()))
        self.ribbon.power_clicked.connect(self._on_power)
        self.manual.message.connect(self.show_message)
        self.edit.message.connect(self.show_message)
        self.run.message.connect(self.show_message)
        self.tools.message.connect(self.show_message)
        self.offsets.message.connect(self.show_message)
        self.probing.message.connect(self.show_message)
        self.tool_change.message.connect(self.show_message)
        backend.add_log_listener(self.diagnostics.add_command)
        inspect_overlay.install(self)            # F12; display only
        self.shortcuts = keyboard.install(self)

        # Live link to Conversational Mill (CAM Q9): app.py turns it on.
        self.cam_link = None
        if cam_link:
            from gui.cam_link import MillLink
            self.cam_link = MillLink(self)
            self.cam_link.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        if start_timer:
            self.timer.start(POLL_MS)
        self.tick()

    # ------------------------------------------------------------------
    def _show(self, r) -> None:
        self.show_message(f"{r.command}: {r.status.value}" + (f" - {r.reason}" if r.reason else ""),
                          "ok" if r.ok else "error")

    def _on_power(self, on: bool) -> None:
        self._show(self.backend.machine_on() if on else self.backend.machine_off())
        self.tick()

    def _style_message(self, color: str) -> None:
        self.message_label.setStyleSheet(
            f"background: {COLORS['bg_status_bar']}; color: {color}; padding: 4px 10px;"
            f" border-radius: 4px;")

    def show_message(self, text: str, level: str = "info") -> None:
        color = {"error": COLORS["status_warning"], "ok": COLORS["status_ok"]}.get(
            level, COLORS["text_secondary"])
        self._style_message(color)
        self.message_label.setText(text)
        self.message_label.setToolTip(
            "<qt>" + escape(text).replace("\n", "<br>") + "</qt>" if "<" in text else text)

    def eventFilter(self, obj, event):  # noqa: N802 (Qt naming)
        if obj in (getattr(self, "tabs", None), getattr(getattr(self, "tabs", None), "tabBar",
                                                         lambda: None)()) and \
                event.type() in (QEvent.Resize, QEvent.Show, QEvent.LayoutRequest):
            self._place_message()
        return super().eventFilter(obj, event)

    def _place_message(self) -> None:
        """Fill the tab row from the last tab to the window edge (lathe layout)."""
        bar = self.tabs.tabBar()
        if bar.count() == 0:
            return
        last = bar.tabRect(bar.count() - 1)
        left = bar.mapTo(self.tabs, last.topRight()).x() + 17
        top = bar.mapTo(self.tabs, bar.rect().topLeft()).y()
        height = min(40, max(0, bar.height() - 8))
        self.message_label.setGeometry(left, top + (bar.height() - height) // 2,
                                       max(0, self.tabs.width() - left - 8), height)
        self.message_label.raise_()

    def changeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        """Losing activation releases any held on-screen panel button."""
        if event.type() == QEvent.ActivationChange and not self.isActiveWindow() \
                and getattr(self, "sim_panel", None) is not None:
            self.sim_panel.release_buttons()
        super().changeEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        """Stop polling and release the backend (removes the HAL component)."""
        self.timer.stop()
        if self.cam_link is not None:
            self.cam_link.stop()
        self.run.close_review()
        self.edit.close_checks()
        self.gate.close()
        try:
            self.backend.close()
        except Exception:  # noqa: BLE001 - never block closing the window
            logger.exception("backend close failed")
        super().closeEvent(event)

    # ------------------------------------------------------------------
    def tick(self) -> None:
        try:
            s = self.backend.poll()
        except Exception:  # noqa: BLE001 - unexpected failure outside the normal link-loss path
            logger.exception("backend poll failed")
            s = self.backend.poll_failed("Backend poll failed")
            self._last_request_seen = None
            self.gate.invalidate()
            self.show_message("Backend poll failed: link lost, commands locked", "error")
            # Paint the missing sample everywhere, including the request gate.
        retry, self._retry_display = self._retry_display, False
        try:
            self._paint_snapshot(s)
        except Exception:  # A failed widget must not escape the Qt timer callback.
            if not self._display_failed:
                logger.exception("display refresh failed")
            self._last_request_seen = None
            self.gate.invalidate()
            self.run.cancel_confirmation()
            self._lock_display(True)
            self.restore_display.setEnabled(False)
            return
        if self._display_failed:
            self._last_request_seen = None
            fresh = s.connected and s.freshness is Freshness.FRESH
            self.restore_display.setEnabled(fresh)
            if not (retry and fresh):
                return
            self._lock_display(False)
            self.show_message("Display refreshed. Verify machine state before continuing.")
        self._handle_start_request(s)
        if self.cam_link is not None:
            try:
                self.cam_link.tick()
            except Exception:  # noqa: BLE001 - the link must never stop the poll
                logger.exception("CAM link snapshot failed")

    def _request_refresh(self):
        self._retry_display = True

    def _lock_display(self, locked):
        self._display_failed = locked
        self.display_warning.setVisible(locked)
        self.display_abort.setVisible(locked)
        self.restore_display.setVisible(locked)
        # Leave the independent window Escape shortcut and E-stop button accessible.
        for widget in (self.tabs, self.tool_change, self.ribbon.btn_reset,
                       self.ribbon.btn_power, self.ribbon.btn_coords,
                       self.ribbon.btn_in, self.ribbon.btn_mm):
            widget.setEnabled(not locked)

    def _paint_snapshot(self, s):
        self.gate.poll(s)
        self.job.observe(s)
        band = self.job.dry_run.band(s)
        if band != self.dry_run_band.text():
            self.dry_run_band.setText(band)
        self.dry_run_band.setVisible(bool(band))
        self.ribbon.update_snapshot(s)
        self.manual.update_snapshot(s)
        self.ribbon.set_drive_states(self.manual.wheel_state)
        self.edit.update_snapshot(s)
        self.run.update_snapshot(s)
        self.tools.update_snapshot(s)
        self.offsets.update_snapshot(s)
        self.probing.update_snapshot(s)
        self.tool_change.update_snapshot(s)
        self.diagnostics.update_snapshot(s)
        for m in s.messages:
            self.show_message(m)
        self._update_link_caption(s)

    def _update_link_caption(self, s) -> None:
        from machine.interface import link_block_reason

        reason = link_block_reason(s)
        if reason:
            detail = reason if s.connected else s.fault_reason or "no link"
            self.run.set_start_gate_text(f"Commands locked: {detail}", "error")
        elif self._link_caption:
            # Clear only on recovery, before any new Start result is displayed.
            self.run.set_start_gate_text("")
        self._link_caption = bool(reason)

    def _handle_start_request(self, s) -> None:
        """Validate each new idle Start press once and dispatch at most once."""
        if not s.connected or s.freshness is not Freshness.FRESH:
            self._last_request_seen = None
            return
        req = s.pending_start_request
        previous, self._last_request_seen = self._last_request_seen, req
        if previous is None or req == previous:
            return
        if req <= 0 or req != previous + 1:
            self.run.set_start_gate_text(
                "Start counter changed unexpectedly. Check panel before a new press.", "error")
            return
        # Consume the request counter above even when the modal review blocks
        # dispatch. Closing the dialog must not replay this Start.
        why = (("resume review open: close it and press Start again"
                if self.run.reviewing_resume else "")
               or validate_start(s, self.run.resume_editor_status(s) or self.edit.editor_status())
               or self.gate.start_block_reason(s))
        if why:
            self.run.set_start_gate_text(f"Start refused: {why}", "error")
            self.show_message(f"Cycle Start refused: {why}", "error")
            return
        r = self.backend.run_program(req)
        if r.ok:
            self.gate.note_started()
        self._show(r)
        resumed = self.run.resume_editor_status(s) is not None
        self.run.set_start_gate_text(
            ("Resume started" if resumed else "Started from line one") if r.ok
            else f"Start refused: {r.reason}",
            "ok" if r.ok else "error")


def enable_lathe_dpi() -> None:
    """Windows only, before QApplication exists: draw text at 96 DPI like the
    lathe, so Windows display scaling cannot change the layout (lathe
    _enable_live_dpi_emulation). Set QT_FONT_DPI yourself to override."""
    if sys.platform == "win32":
        os.environ.setdefault("QT_FONT_DPI", str(LATHE_DPI))


def lathe_window_plan(avail_w: int, avail_h: int) -> str:
    """'maximize' on a screen no larger than the lathe's, else 'pinned'."""
    tw, th = LIVE_SCREEN_SIZE
    return "maximize" if avail_w <= tw or avail_h <= th else "pinned"


def show_at_lathe_size(window: QMainWindow) -> None:
    """Show exactly like the lathe GUI, but PINNED (owner, 2026-12-15).

    On a 1920x1080 screen: maximized, as on the lathe. On a larger screen:
    the outer frame is fixed at 1920x1080 (16:9) and centred, and cannot be
    resized, so the layout always matches the machine screen pixel for pixel.
    """
    screen = window.screen() or QApplication.primaryScreen()
    avail = screen.availableGeometry()
    if lathe_window_plan(avail.width(), avail.height()) == "maximize":
        window.showMaximized()
        return
    window.move(avail.topLeft() + QPoint(20, 20))   # open on the target screen first
    window.show()
    tw, th = LIVE_SCREEN_SIZE
    extra_w = window.frameGeometry().width() - window.width()
    extra_h = window.frameGeometry().height() - window.height()
    window.setFixedSize(tw - extra_w, th - extra_h)
    frame = window.frameGeometry()
    frame.moveCenter(avail.center())
    window.move(frame.topLeft())
    logger.info("Window pinned to the lathe's %dx%d (screen %dx%d)",
                tw, th, avail.width(), avail.height())


def apply_theme(app: QApplication) -> None:
    load_bundled_fonts()
    pal = QPalette()
    for role, key in ((QPalette.Window, "bg_base"), (QPalette.WindowText, "text_primary"),
                      (QPalette.Base, "bg_panel"), (QPalette.AlternateBase, "bg_surface"),
                      (QPalette.ToolTipBase, "bg_surface"), (QPalette.ToolTipText, "text_primary"),
                      (QPalette.Text, "text_primary"), (QPalette.Button, "bg_panel"),
                      (QPalette.ButtonText, "text_primary"), (QPalette.Highlight, "btn_primary"),
                      (QPalette.HighlightedText, "text_primary")):
        pal.setColor(role, QColor(COLORS[key]))
    app.setPalette(pal)
    app.setStyleSheet(STYLESHEET)


__all__ = ["MainWindow", "apply_theme", "enable_lathe_dpi", "show_at_lathe_size", "PowerState"]
