"""Mill GUI main window.

Layout from Industry CAM / the mill prototype: status ribbon on top, tab
widget below, messages in the tab row. One QTimer polls the backend and
hands the same snapshot to every page, so no page polls on its own.

Carried over: dark palette, ribbon-plus-tabs shell, 1920x1080 live screen
target, software E-stop (does not replace the hardwired chain). Replaced:
backend auto-selection (now explicit), lathe tabs and cycle-button polling.
"""

from __future__ import annotations

import logging
from typing import Optional

from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import (
    QApplication, QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget,
)

from gui.colors import COLORS, STYLESHEET
from gui.components.status_ribbon import StatusRibbon
from gui.edit.edit_tab import EditTab
from gui.manual.manual_tab import ManualTab
from gui.placeholders import placeholder
from gui.setup.diagnostics_tab import DiagnosticsTab
from gui.start_gate import validate_start
from gui.unit_state import UnitState
from machine.interface import MachineBackend, OperatingMode, PowerState
from machine.units import DisplayUnits

logger = logging.getLogger(__name__)

APP_NAME = "Industry Mill 3040"
POLL_MS = 50
LIVE_SCREEN_SIZE = (1920, 1080)
TAB_ORDER = ("Manual", "Run", "Edit", "Tools", "Offsets", "Probing", "Diagnostics", "Help")


class MainWindow(QMainWindow):
    def __init__(self, backend: MachineBackend, start_timer: bool = True,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = UnitState(DisplayUnits.INCH)     # every session starts in inches
        self._last_request_seen = 0
        self.setWindowTitle(f"{APP_NAME} — {backend.mode.value.upper()}")
        self.resize(*LIVE_SCREEN_SIZE)

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.ribbon = StatusRibbon(backend.mode, self.units)
        lay.addWidget(self.ribbon)
        self.message_label = QLabel("")
        self.message_label.setObjectName("messageLine")
        self.message_label.setStyleSheet(
            f"background: {COLORS['bg_status_bar']}; color: {COLORS['text_secondary']};"
            f" padding: 4px 10px;")
        lay.addWidget(self.message_label)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        sim_panel = None
        if backend.mode is OperatingMode.OFFLINE:
            from gui.manual.sim_panel import SimPanel   # offline only, by design
            sim_panel = SimPanel(backend)
        self.sim_panel = sim_panel
        self.manual = ManualTab(backend, self.units, sim_panel)
        self.edit = EditTab(backend, self.units)
        self.diagnostics = DiagnosticsTab()
        pages = {"Manual": self.manual, "Edit": self.edit, "Diagnostics": self.diagnostics}
        for title in TAB_ORDER:
            self.tabs.addTab(pages.get(title) or placeholder(title), title)
        lay.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

        self.ribbon.estop_clicked.connect(lambda: self._show(backend.estop()))
        self.ribbon.reset_clicked.connect(lambda: self._show(backend.estop_reset()))
        self.ribbon.power_clicked.connect(self._on_power)
        self.manual.message.connect(self.show_message)
        self.edit.message.connect(self.show_message)
        backend.add_log_listener(self.diagnostics.add_command)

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

    def show_message(self, text: str, level: str = "info") -> None:
        color = {"error": COLORS["status_warning"], "ok": COLORS["status_ok"]}.get(
            level, COLORS["text_secondary"])
        self.message_label.setStyleSheet(
            f"background: {COLORS['bg_status_bar']}; color: {color}; padding: 4px 10px;")
        self.message_label.setText(text)

    # ------------------------------------------------------------------
    def tick(self) -> None:
        try:
            s = self.backend.poll()
        except Exception:  # noqa: BLE001 - keep the GUI alive, lock by showing
            logger.exception("backend poll failed")
            self.show_message("Backend poll failed: commands locked", "error")
            return
        self.ribbon.update_snapshot(s)
        self.manual.update_snapshot(s)
        self.edit.update_snapshot(s)
        self.diagnostics.update_snapshot(s)
        for m in s.messages:
            self.show_message(m)
        self._handle_start_request(s)
        if not s.connected:
            self.manual.set_start_gate_text(f"Commands locked: {s.fault_reason or 'no link'}",
                                            "error")

    def _handle_start_request(self, s) -> None:
        """Validate each new idle Start press once and dispatch at most once."""
        req = s.pending_start_request
        if req <= self._last_request_seen:
            return
        self._last_request_seen = req
        why = validate_start(s, self.edit.editor_status())
        if why:
            self.manual.set_start_gate_text(f"Start refused: {why}", "error")
            self.show_message(f"Cycle Start refused: {why}", "error")
            return
        r = self.backend.run_program(req)
        self._show(r)
        self.manual.set_start_gate_text(
            "Started from line one" if r.ok else f"Start refused: {r.reason}",
            "ok" if r.ok else "error")


def apply_theme(app: QApplication) -> None:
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


__all__ = ["MainWindow", "apply_theme", "PowerState"]
