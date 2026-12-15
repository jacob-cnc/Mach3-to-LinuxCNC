"""Help tab: operator topics and a mill G-code quick reference.

Layout follows the lathe Help tab (topic tree and browser, plus a
searchable code table); the content is written for this mill.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget,
    QTableWidgetItem, QTabWidget, QTextBrowser, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS
from gui.help.content import TOPICS
from gui.help.gcode_reference import CODES, mock_simulates

CSS = (f"<style>body {{ color: {COLORS['text_primary']}; font-size: {FONTS['ui_size'] + 1}pt; }}"
       f" h2 {{ color: {COLORS['text_primary']}; }} th {{ text-align: left; }}"
       f" code {{ font-family: '{FONTS['mono_family']}'; }}</style>")


class HelpTab(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        self.sub = QTabWidget()
        self.sub.addTab(self._build_docs(), "Operator guide")
        self.sub.addTab(self._build_codes(), "G-code reference")
        lay.addWidget(self.sub)

    # ---------------------------------------------------------------- docs
    def _build_docs(self) -> QWidget:
        w = QWidget()
        row = QHBoxLayout(w)
        left = QVBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search topics")
        self.search.textChanged.connect(self._filter_topics)
        left.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        cats: dict[str, QTreeWidgetItem] = {}
        for i, (cat, title, _html) in enumerate(TOPICS):
            parent = cats.get(cat)
            if parent is None:
                parent = cats[cat] = QTreeWidgetItem(self.tree, [cat])
                parent.setFlags(parent.flags() & ~Qt.ItemIsSelectable)
            item = QTreeWidgetItem(parent, [title])
            item.setData(0, Qt.UserRole, i)
        self.tree.expandAll()
        self.tree.currentItemChanged.connect(lambda cur, _prev: self._show_item(cur))
        left.addWidget(self.tree, 1)
        lw = QWidget()
        lw.setLayout(left)
        lw.setFixedWidth(360)
        row.addWidget(lw)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        row.addWidget(self.browser, 1)
        self.show_topic(0)
        return w

    def show_topic(self, index: int) -> None:
        self.browser.setHtml(CSS + TOPICS[index][2])
        self._current = index

    def _show_item(self, item: Optional[QTreeWidgetItem]) -> None:
        if item is not None and item.data(0, Qt.UserRole) is not None:
            self.show_topic(int(item.data(0, Qt.UserRole)))

    def _filter_topics(self, text: str) -> None:
        needle = text.strip().lower()
        first = title_hit = None
        for c in range(self.tree.topLevelItemCount()):
            cat = self.tree.topLevelItem(c)
            any_visible = False
            for k in range(cat.childCount()):
                item = cat.child(k)
                i = int(item.data(0, Qt.UserRole))
                hit = not needle or needle in (TOPICS[i][1] + TOPICS[i][2]).lower()
                item.setHidden(not hit)
                any_visible |= hit
                if hit and first is None:
                    first = item
                if hit and title_hit is None and needle in TOPICS[i][1].lower():
                    title_hit = item
            cat.setHidden(not any_visible)
        best = title_hit or first
        if best is not None and needle:
            self.tree.setCurrentItem(best)

    # --------------------------------------------------------------- codes
    def _build_codes(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.code_filter = QLineEdit()
        self.code_filter.setPlaceholderText("Filter by code, category or description")
        self.code_filter.textChanged.connect(self._filter_codes)
        lay.addWidget(self.code_filter)
        self.codes = QTableWidget(len(CODES), 5)
        self.codes.setHorizontalHeaderLabels(
            ("Code", "Category", "Description", "Example", "Offline mock"))
        self.codes.verticalHeader().setVisible(False)
        self.codes.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.codes.setSelectionBehavior(QAbstractItemView.SelectRows)
        hh = self.codes.horizontalHeader()
        for c in range(5):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c == 2 else
                                    QHeaderView.ResizeToContents)
        for r, (code, cat, desc, ex) in enumerate(CODES):
            for c, text in enumerate((code, cat, desc, ex,
                                      "simulated" if mock_simulates(code) else "-")):
                self.codes.setItem(r, c, QTableWidgetItem(text))
        lay.addWidget(self.codes, 1)
        return w

    def _filter_codes(self, text: str) -> None:
        needle = text.strip().lower()
        for r, row in enumerate(CODES):
            self.codes.setRowHidden(r, bool(needle) and needle not in " ".join(row).lower())
