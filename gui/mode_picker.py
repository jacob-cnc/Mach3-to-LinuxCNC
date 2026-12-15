"""Start-up mode picker for the desktop launcher. Offers Offline and LinuxCNC
Sim only. Live is deliberately absent: it needs the command line and
--confirm-live on the machine PC."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtWidgets import QDialog, QLabel, QVBoxLayout

from gui.colors import COLORS
from gui.components.widgets import big_button


class ModePicker(QDialog):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Industry Mill 3040 - choose mode")
        self.choice: Optional[str] = None
        lay = QVBoxLayout(self)
        title = QLabel("Choose how to start the mill GUI")
        title.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 14pt; font-weight: bold;")
        lay.addWidget(title)
        for mode, text, note, color in (
                ("offline", "Offline mock", "Simulated machine and panel. Works on any PC.",
                 "purple_dark"),
                ("sim", "LinuxCNC simulation", "Attaches to a running LinuxCNC sim profile. "
                 "Without LinuxCNC (e.g. on Windows) it opens disconnected.", "btn_primary")):
            b = big_button(text, color)
            b.setObjectName(f"pick_{mode}")
            b.setMinimumHeight(56)
            b.clicked.connect(lambda _=False, m=mode: self._pick(m))
            lay.addWidget(b)
            n = QLabel(note)
            n.setWordWrap(True)
            n.setStyleSheet(f"color: {COLORS['text_secondary']};")
            lay.addWidget(n)
        live = QLabel("Live machine mode is not available from this launcher.")
        live.setStyleSheet(f"color: {COLORS['text_subtle']};")
        lay.addWidget(live)
        self.setMinimumWidth(440)

    def _pick(self, mode: str) -> None:
        self.choice = mode
        self.accept()


def pick_mode() -> Optional[str]:
    dlg = ModePicker()
    dlg.exec_()
    return dlg.choice
