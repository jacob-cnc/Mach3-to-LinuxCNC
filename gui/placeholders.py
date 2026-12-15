"""Placeholder pages for planned tabs. Each names what it will hold and the
plan item that releases it, so nobody mistakes a stub for a feature."""

from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QVBoxLayout, QWidget

from gui.colors import COLORS

PLANNED: dict = {}     # every planned tab is built; kept for future stubs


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
