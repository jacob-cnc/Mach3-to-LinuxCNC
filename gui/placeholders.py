"""Placeholder pages for planned tabs. Each names what it will hold and the
plan item that releases it, so nobody mistakes a stub for a feature."""

from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QVBoxLayout, QWidget

from gui.colors import COLORS

PLANNED = {
    "Run": ("Program run view: loaded file, current line, LinuxCNC preview, run-from-line",
            "P4.7 / P8"),
    "Tools": ("Mill tool table: diameter, length offset, persistence", "P4.2, P8"),
    "Offsets": ("Work offsets G54-G59.3 and G92 review", "P8"),
    "Probing": ("Work probe routines (edge, corner, bore/boss, Z surface) and tool "
                "height measurement. Reserved I12/I13; routines after PR1-PR5", "PR1-PR5"),
    "Help": ("Operator help and G-code reference (mill subset)", "P10"),
}


def placeholder(title: str) -> QWidget:
    purpose, gate = PLANNED[title]
    w = QWidget()
    w.setObjectName(f"placeholder_{title}")
    lay = QVBoxLayout(w)
    lay.setAlignment(Qt.AlignCenter)
    for text, size, extra in ((title, 20, "font-weight: bold;"), (purpose, 13, "font-style: italic;"),
                              (f"Not built yet • released by {gate}", 11, "")):
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setAlignment(Qt.AlignCenter)
        lab.setStyleSheet(f"color: {COLORS['text_disabled']}; font-size: {size}pt; {extra}")
        lay.addWidget(lab)
    return w
