"""G-code editor widgets carried over from Industry CAM Engine.

Source: Industry-CAM-Engine gui/edit_tab.py at ff97050, classes
GCodeHighlighter, LineNumberArea, GCodeEditor and FindReplaceBar, copied with
these changes only: axis-word highlighting includes Y and J for the mill
(lathe: X Z I K R F), and FindReplaceBar.replace_all returns the count.
The lathe EditTab itself (conversational pipeline, sim viewer) is not copied;
gui/edit/edit_tab.py builds the mill tab around these widgets.
"""

from typing import Optional

from PyQt5.QtCore import Qt, QRegExp, QRect, QSize
from PyQt5.QtGui import (
    QColor, QFont, QFontMetrics, QPainter, QSyntaxHighlighter,
    QTextCharFormat, QTextCursor, QTextDocument,
)
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QPlainTextEdit, QTextEdit, QPushButton, QLabel, QLineEdit,
)

from gui.colors import COLORS, FONTS


# ---------------------------------------------------------------------------
# Syntax Highlighter
# ---------------------------------------------------------------------------

class GCodeHighlighter(QSyntaxHighlighter):
    """Syntax highlighter for G-code with per-code color differentiation.

    Color scheme:
        G00/G0  — Red (rapid, danger-awareness)
        G01/G1  — Green (linear feed, safe cutting)
        G02/G2  — Cyan (arc CW)
        G03/G3  — Magenta/purple (arc CCW)
        G20/G21 — Gray (units)
        G28/G30 — Orange-red (machine home/reference)
        G40-G43 — Teal (cutter comp / tool length)
        G54-G59 — Slate blue (work offsets)
        G90/G91 — Muted gold (absolute/incremental)
        G96/G97 — Warm amber (CSS/RPM)
        Other G  — Default blue
        M-codes — Sage green (spindle, coolant, program)
        Axis words — Amber (X, Z, I, K, R, F + values)
        N-numbers — Subtle gray
        Comments — Dim green italic
    """

    def __init__(self, document: QTextDocument):
        super().__init__(document)
        self._rules = []          # (QRegExp, QTextCharFormat) — general rules
        self._g_code_formats = {} # {pattern_str: QTextCharFormat} — specific G-codes
        self._setup_rules()

    def _setup_rules(self):
        """Define highlighting rules with per-G-code colors."""

        # --- Specific G-code colors (matched first, highest priority) ---
        # Rapid: red
        self._add_g_code_rule(r'\bG0?0\b', "#E06060", bold=True)
        # Linear feed: green
        self._add_g_code_rule(r'\bG0?1\b', "#5EBB7A", bold=True)
        # Arc CW: cyan
        self._add_g_code_rule(r'\bG0?2\b', "#5EC4D4", bold=True)
        # Arc CCW: purple/magenta
        self._add_g_code_rule(r'\bG0?3\b', "#C07ADB", bold=True)
        # Dwell: muted orange
        self._add_g_code_rule(r'\bG0?4\b', "#D4A054", bold=True)
        # Units (G20/G21): gray
        self._add_g_code_rule(r'\bG2[01]\b', "#9AAFC2", bold=True)
        # Machine home/reference (G28/G30): orange-red
        self._add_g_code_rule(r'\bG(28|30)\b', "#E08050", bold=True)
        # Cutter comp / tool length (G40-G43): teal
        self._add_g_code_rule(r'\bG4[0-3]\b', "#4DB8A8", bold=True)
        # Work offsets (G54-G59): slate blue
        self._add_g_code_rule(r'\bG5[4-9]\b', "#7B9ED4", bold=True)
        # Absolute/Incremental (G90/G91): muted gold
        self._add_g_code_rule(r'\bG9[01]\b', "#C4A84D", bold=True)
        # CSS/RPM (G96/G97): warm amber
        self._add_g_code_rule(r'\bG9[67]\b', "#E5A84D", bold=True)
        # Cancel canned cycle (G80): gray
        self._add_g_code_rule(r'\bG80\b', "#9AAFC2", bold=True)
        # Canned cycles (G81-G89): light blue
        self._add_g_code_rule(r'\bG8[1-9]\b', "#7BB9EE", bold=True)

        # --- Fallback: any other G-code not matched above → default blue ---
        g_fallback = QTextCharFormat()
        g_fallback.setForeground(QColor("#7BB9EE"))
        g_fallback.setFontWeight(QFont.Bold)
        self._rules.append((
            QRegExp(r'\bG\d{1,3}(\.\d+)?\b', Qt.CaseInsensitive),
            g_fallback,
        ))

        # --- M-codes: sage green ---
        m_format = QTextCharFormat()
        m_format.setForeground(QColor("#5E9E91"))
        m_format.setFontWeight(QFont.Bold)
        self._rules.append((
            QRegExp(r'\bM\d{1,3}\b', Qt.CaseInsensitive),
            m_format,
        ))

        # --- Axis words (X, Y, Z, I, J, K, R, F + value): amber (mill: Y, J added) ---
        axis_format = QTextCharFormat()
        axis_format.setForeground(QColor("#E5A84D"))
        self._rules.append((
            QRegExp(r'\b[XYZIJKRF][+-]?\d*\.?\d+\b', Qt.CaseInsensitive),
            axis_format,
        ))

        # --- S-word (spindle speed): warm pink ---
        s_format = QTextCharFormat()
        s_format.setForeground(QColor("#D4789A"))
        self._rules.append((
            QRegExp(r'\bS\d+\.?\d*\b', Qt.CaseInsensitive),
            s_format,
        ))

        # --- T-word (tool number): light orange ---
        t_format = QTextCharFormat()
        t_format.setForeground(QColor("#E0A060"))
        t_format.setFontWeight(QFont.Bold)
        self._rules.append((
            QRegExp(r'\bT\d{1,4}\b', Qt.CaseInsensitive),
            t_format,
        ))

        # --- N-numbers: subtle gray ---
        n_format = QTextCharFormat()
        n_format.setForeground(QColor("#7A8A9A"))
        self._rules.append((
            QRegExp(r'\bN\d+\b', Qt.CaseInsensitive),
            n_format,
        ))

        # --- Parenthetical comments: dim green italic ---
        comment_paren_format = QTextCharFormat()
        comment_paren_format.setForeground(QColor("#6B9E6B"))
        comment_paren_format.setFontItalic(True)
        self._rules.append((
            QRegExp(r'\([^)]*\)'),
            comment_paren_format,
        ))

        # --- Semicolon comments: dim green italic ---
        comment_semi_format = QTextCharFormat()
        comment_semi_format.setForeground(QColor("#6B9E6B"))
        comment_semi_format.setFontItalic(True)
        self._rules.append((
            QRegExp(r';.*$'),
            comment_semi_format,
        ))

    def _add_g_code_rule(self, pattern: str, color: str, bold: bool = False):
        """Add a specific G-code highlighting rule (high priority)."""
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        if bold:
            fmt.setFontWeight(QFont.Bold)
        self._g_code_formats[pattern] = (QRegExp(pattern, Qt.CaseInsensitive), fmt)

    def highlightBlock(self, text: str):
        """Apply highlighting rules to a block of text.

        Order: general rules first, then specific G-code rules override.
        Comments applied last to override everything inside them.
        """
        # 1. Apply general rules (fallback G-codes, M-codes, axis words, etc.)
        for pattern, fmt in self._rules:
            index = pattern.indexIn(text)
            while index >= 0:
                length = pattern.matchedLength()
                self.setFormat(index, length, fmt)
                index = pattern.indexIn(text, index + length)

        # 2. Apply specific G-code rules (override the fallback blue)
        for _, (pattern, fmt) in self._g_code_formats.items():
            index = pattern.indexIn(text)
            while index >= 0:
                length = pattern.matchedLength()
                self.setFormat(index, length, fmt)
                index = pattern.indexIn(text, index + length)

        # 3. Re-apply comments last (they override everything)
        for pattern, fmt in self._rules[-2:]:  # Last two rules are comments
            index = pattern.indexIn(text)
            while index >= 0:
                length = pattern.matchedLength()
                self.setFormat(index, length, fmt)
                index = pattern.indexIn(text, index + length)


# ---------------------------------------------------------------------------
# Line Number Area
# ---------------------------------------------------------------------------

class LineNumberArea(QWidget):
    """Custom widget for displaying line numbers alongside the editor."""

    def __init__(self, editor: "GCodeEditor"):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self._editor.line_number_area_paint_event(event)


# ---------------------------------------------------------------------------
# G-code Editor Widget
# ---------------------------------------------------------------------------

class GCodeEditor(QPlainTextEdit):
    """QPlainTextEdit subclass with line numbers and current line highlight."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._line_number_area = LineNumberArea(self)

        # Connect signals for line number updates
        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)

        self._update_line_number_area_width(0)
        self._highlight_current_line()

        # One block == one visual row: the line-number gutter and the sim
        # playback scroll both count blocks, and wrapped G-code is unreadable.
        self.setLineWrapMode(QPlainTextEdit.NoWrap)

        # Configure editor
        font = QFont(FONTS["mono_family"], FONTS["code_size"])
        font.setStyleHint(QFont.Monospace)
        self.setFont(font)
        self.setTabStopDistance(
            QFontMetrics(font).horizontalAdvance(' ') * 4
        )

        # Style
        self.setStyleSheet(
            f"QPlainTextEdit {{"
            f"  background-color: {COLORS['bg_panel']};"
            f"  color: {COLORS['text_primary']};"
            f"  border: none;"
            f"  selection-background-color: {COLORS['bg_surface']};"
            f"  selection-color: {COLORS['text_primary']};"
            f"}}"
        )

    def line_number_area_width(self) -> int:
        """Calculate the width needed for line numbers."""
        digits = max(1, len(str(self.blockCount())))
        space = 3 + QFontMetrics(self.font()).horizontalAdvance('9') * (digits + 1)
        return space

    def _update_line_number_area_width(self, _new_block_count: int):
        """Update viewport margins when block count changes."""
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect, dy):
        """Scroll or repaint the line number area."""
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(0, rect.y(),
                                          self._line_number_area.width(),
                                          rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width(0)

    def _highlight_current_line(self):
        """Highlight the current line with a subtle background."""
        extra_selections = []
        if not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            line_color = QColor(COLORS["bg_surface"])
            line_color.setAlpha(80)
            selection.format.setBackground(line_color)
            selection.format.setProperty(
                QTextCharFormat.FullWidthSelection, True
            )
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extra_selections.append(selection)
        self.setExtraSelections(extra_selections)

    def resizeEvent(self, event):
        """Resize the line number area when the editor is resized."""
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_number_area.setGeometry(
            QRect(cr.left(), cr.top(),
                  self.line_number_area_width(), cr.height())
        )

    def line_number_area_paint_event(self, event):
        """Paint line numbers in the line number area."""
        painter = QPainter(self._line_number_area)
        painter.fillRect(event.rect(), QColor(COLORS["bg_base"]))

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block)
                  .translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())

        font = self.font()
        painter.setFont(font)

        current_line = self.textCursor().blockNumber()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                if block_number == current_line:
                    painter.setPen(QColor(COLORS["text_primary"]))
                else:
                    painter.setPen(QColor(COLORS["text_disabled"]))
                painter.drawText(
                    0, top,
                    self._line_number_area.width() - 4,
                    int(self.blockBoundingRect(block).height()),
                    Qt.AlignRight | Qt.AlignVCenter,
                    number,
                )
            block = block.next()
            if not block.isValid():
                break          # past the last block: nothing left to measure
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_number += 1

        painter.end()


# ---------------------------------------------------------------------------
# Find/Replace Bar
# ---------------------------------------------------------------------------

class FindReplaceBar(QWidget):
    """Find and Replace bar widget, hidden by default."""

    def __init__(self, editor: GCodeEditor, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._editor = editor
        self.setVisible(False)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        self.setStyleSheet(
            f"QWidget {{ background-color: {COLORS['bg_surface']}; }}"
        )

        # Find field
        find_label = QLabel("Find:")
        find_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
        layout.addWidget(find_label)

        self._find_field = QLineEdit()
        self._find_field.setPlaceholderText("Search...")
        self._find_field.setMinimumWidth(160)
        self._find_field.returnPressed.connect(self.find_next)
        layout.addWidget(self._find_field)

        # Find buttons
        btn_next = QPushButton("Next")
        btn_next.setFixedHeight(32)
        btn_next.clicked.connect(self.find_next)
        layout.addWidget(btn_next)

        btn_prev = QPushButton("Prev")
        btn_prev.setFixedHeight(32)
        btn_prev.clicked.connect(self.find_prev)
        layout.addWidget(btn_prev)

        # Separator
        sep = QLabel("|")
        sep.setStyleSheet(f"color: {COLORS['border_normal']};")
        layout.addWidget(sep)

        # Replace field
        replace_label = QLabel("Replace:")
        replace_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
        layout.addWidget(replace_label)

        self._replace_field = QLineEdit()
        self._replace_field.setPlaceholderText("Replace with...")
        self._replace_field.setMinimumWidth(160)
        layout.addWidget(self._replace_field)

        # Replace buttons
        btn_replace = QPushButton("Replace")
        btn_replace.setFixedHeight(32)
        btn_replace.clicked.connect(self.replace_current)
        layout.addWidget(btn_replace)

        btn_replace_all = QPushButton("Replace All")
        btn_replace_all.setFixedHeight(32)
        btn_replace_all.clicked.connect(self.replace_all)
        layout.addWidget(btn_replace_all)

        layout.addStretch()

        # Close button
        btn_close = QPushButton("✕")
        btn_close.setFixedSize(28, 28)
        btn_close.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {COLORS['text_secondary']};"
            f" border: none; font-size: 14px; }}"
            f"QPushButton:hover {{ color: {COLORS['text_primary']}; }}"
        )
        btn_close.clicked.connect(self.hide)
        layout.addWidget(btn_close)

    def show_bar(self):
        """Show the find/replace bar and focus the search field."""
        self.setVisible(True)
        self._find_field.setFocus()
        self._find_field.selectAll()

    def find_next(self):
        """Find the next occurrence of the search text."""
        text = self._find_field.text()
        if not text:
            return
        if not self._editor.find(text):
            # Wrap around to beginning
            cursor = self._editor.textCursor()
            cursor.movePosition(QTextCursor.Start)
            self._editor.setTextCursor(cursor)
            self._editor.find(text)

    def find_prev(self):
        """Find the previous occurrence of the search text."""
        text = self._find_field.text()
        if not text:
            return
        if not self._editor.find(text, QTextDocument.FindBackward):
            # Wrap around to end
            cursor = self._editor.textCursor()
            cursor.movePosition(QTextCursor.End)
            self._editor.setTextCursor(cursor)
            self._editor.find(text, QTextDocument.FindBackward)

    def replace_current(self):
        """Replace the current selection if it matches the search text."""
        text = self._find_field.text()
        replacement = self._replace_field.text()
        if not text:
            return
        cursor = self._editor.textCursor()
        if cursor.hasSelection() and cursor.selectedText() == text:
            cursor.insertText(replacement)
        self.find_next()

    def replace_all(self):
        """Replace all occurrences of the search text."""
        text = self._find_field.text()
        replacement = self._replace_field.text()
        if not text:
            return
        # Use document-level replace for efficiency
        doc = self._editor.document()
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        count = 0
        while True:
            cursor = doc.find(text, cursor)
            if cursor.isNull():
                break
            cursor.insertText(replacement)
            count += 1
        cursor.endEditBlock()
        return count
