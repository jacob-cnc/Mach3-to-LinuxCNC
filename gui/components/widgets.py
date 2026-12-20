"""Small shared widgets in the Industry CAM style (colors.py palette)."""

from __future__ import annotations

import math
from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from gui.colors import COLORS, FONTS, TOUCH, text_on
from gui.unit_state import UnitState
from machine.units import MM_PER_INCH

MONO = f"{FONTS['mono_family']}, {FONTS['fallback_mono']}"


class Section(QGroupBox):
    """Titled panel used to group controls (lathe ribbon look).

    ``collapsible=True`` puts an arrow before the title; clicking the title
    row hides or shows the contents and shrinks the box to its title row. Collapsing only hides widgets; it never
    changes what they do or what the machine does.
    """

    toggled_collapsed = pyqtSignal(bool)
    TITLE_ROW_PX = 26
    COLLAPSED_PX = 34

    def __init__(self, title: str, parent: Optional[QWidget] = None,
                 collapsible: bool = False) -> None:
        super().__init__(title, parent)
        self._title = title
        self.collapsible = collapsible
        self.collapsed = False
        self._hidden_by_collapse: list = []
        if collapsible:
            self.setTitle(f"\u25be  {title}")
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Click the title to hide or show this section")
        self.setStyleSheet(
            f"QGroupBox {{ background-color: {COLORS['bg_panel']};"
            f" border: 1px solid {COLORS['border_normal']}; border-radius: 6px;"
            f" margin-top: 14px; padding: 10px 8px 8px 8px; }}"
            f"QGroupBox::title {{ subcontrol-origin: margin; left: 10px;"
            f" padding: 0 4px; color: {COLORS['text_subtle']}; font-weight: 600; }}"
            f"QLabel {{ background: transparent; }}")
        self.body = QVBoxLayout(self)
        self.body.setSpacing(6)

    def set_collapsed(self, collapsed: bool) -> None:
        if not self.collapsible or collapsed == self.collapsed:
            return
        self.collapsed = collapsed
        if collapsed:
            self._hidden_by_collapse = [
                w for w in self.findChildren(QWidget, options=Qt.FindDirectChildrenOnly)
                if not w.isHidden()]
            for w in self._hidden_by_collapse:
                w.hide()
            # Shrink the whole box to its title row, even where the layout
            # would stretch it (Jacob 2026-12-16: the bubble fully collapses).
            self.setMaximumHeight(self.COLLAPSED_PX)
        else:
            self.setMaximumHeight(16777215)          # QWIDGETSIZE_MAX
            for w in self._hidden_by_collapse:
                w.show()
            self._hidden_by_collapse = []
        arrow = "\u25b8" if collapsed else "\u25be"
        self.setTitle(f"{arrow}  {self._title}")
        self.toggled_collapsed.emit(collapsed)

    def mousePressEvent(self, ev) -> None:
        if self.collapsible and ev.button() == Qt.LeftButton and \
                ev.pos().y() <= self.TITLE_ROW_PX:
            self.set_collapsed(not self.collapsed)
            ev.accept()
            return
        super().mousePressEvent(ev)


class Chip(QLabel):
    """Rounded status label whose color follows a level."""

    LEVELS = {
        "ok": ("status_ok", "text_primary"),
        "warn": ("status_warning", "text_on_light"),
        "error": ("status_error", "text_primary"),
        "info": ("status_info", "text_primary"),
        "idle": ("bg_surface", "text_secondary"),
        "purple": ("purple_dark", "text_primary"),
    }

    def __init__(self, text: str = "", level: str = "idle",
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(TOUCH["row_height"] - 6)
        self.set(text, level)

    def set(self, text: str, level: str = "idle") -> None:
        bg, fg = self.LEVELS.get(level, self.LEVELS["idle"])
        self.setText(text)
        self.level = level
        # Reapplying an identical Qt stylesheet repolishes the widget every poll.
        style = (f"QLabel {{ background-color: {COLORS[bg]}; color: {COLORS[fg]};"
                 f" border-radius: 5px; padding: 4px 10px; font-weight: bold; }}")
        if self.styleSheet() != style:
            self.setStyleSheet(style)


class Lamp(QLabel):
    """Round indicator for a button or input level."""

    def __init__(self, text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(80, 32)
        self.set(False)

    def set(self, on: bool, color: str = "status_ok") -> None:
        self.on = on
        bg = COLORS[color] if on else COLORS["bg_surface"]
        fg = text_on(color) if on else COLORS["text_disabled"]
        style = (f"QLabel {{ background: {bg}; color: {fg};"
                 f" border-radius: 16px; padding: 2px 10px; font-weight: bold; }}")
        if self.styleSheet() != style:
            self.setStyleSheet(style)


class StatusDot(QLabel):
    """Small coloured dot for a state; the state word is in .state and the tooltip."""

    COLORS_BY_KIND = {"ok": "status_ok", "info": "status_info", "warn": "status_warning",
                      "idle": "text_disabled"}

    def __init__(self, parent: Optional[QWidget] = None, size: int = 16) -> None:
        super().__init__("", parent)
        self._size = size
        self.setFixedSize(size, size)
        self.state = ""
        self.kind = ""
        self.set("", "idle")

    def set(self, state: str, kind: str = "idle") -> None:
        self.state, self.kind = state, kind
        color = COLORS[self.COLORS_BY_KIND.get(kind, kind)]
        style = f"QLabel {{ background: {color}; border-radius: {self._size // 2}px; }}"
        if self.styleSheet() != style:
            self.setStyleSheet(style)
        self.setToolTip(state)


def big_button(text: str, color: str = "btn_primary", checkable: bool = False) -> QPushButton:
    """Flat bordered button (lathe controller / CAM look) filled with ``color``."""
    b = QPushButton(text)
    b.setCheckable(checkable)
    b.setMinimumHeight(TOUCH["button_height"])
    border = {"btn_primary": COLORS["border_normal"], "btn_danger": "#F87985"}.get(
        color, COLORS["accent"])
    hover = COLORS["btn_primary_hover"] if color == "btn_primary" else COLORS[color]
    b.setStyleSheet(
        f"QPushButton {{ background-color: {COLORS[color]}; color: {text_on(color)};"
        f" border: 1px solid {border}; border-radius: 4px;"
        f" padding: 4px 12px; font-weight: 600; }}"
        f"QPushButton:hover {{ background-color: {hover}; border-color: {COLORS['accent']}; }}"
        f"QPushButton:checked {{ background-color: {COLORS['btn_generate']};"
        f" color: {COLORS['text_primary']}; border: 2px solid {COLORS['border_focused']}; }}"
        f"QPushButton:disabled {{ background-color: {COLORS['bg_panel']};"
        f" color: {COLORS['text_disabled']}; border-color: {COLORS['bg_surface']}; }}")
    return b


def value_label(text: str = "", size: int = 0) -> QLabel:
    lab = QLabel(text)
    pt = size or FONTS["ui_size"] + 1
    lab.setStyleSheet(f"color: {COLORS['text_primary']}; font-family: {MONO};"
                      f" font-size: {pt}pt;")
    return lab


def caption(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setStyleSheet(f"color: {COLORS['text_secondary']};")
    return lab


def hline() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setStyleSheet(f"color: {COLORS['border_normal']};")
    return f


class LengthEntry(QWidget):
    """Unit-aware length entry. Value is stored in inches.

    The operator types in the current display unit. On a unit change an
    unfinished edit is resolved first: a valid entry is committed, an invalid
    one is reverted (PROJECT_PLAN: resolve unfinished edits before switching).
    """

    committed = pyqtSignal(float)    # inches
    cleared = pyqtSignal()           # optional entries only: emptied by the operator

    def __init__(self, units: UnitState, value_in: Optional[float] = 0.0,
                 parent: Optional[QWidget] = None, optional: bool = False) -> None:
        super().__init__(parent)
        self._units = units
        self._optional = optional
        self._value_in = value_in
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        self.edit.setStyleSheet(f"font-family: {MONO};")
        self.edit.setAlignment(Qt.AlignRight)
        self.suffix = caption("")
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.suffix)
        self.edit.editingFinished.connect(self._commit)
        units.about_to_change.connect(lambda _u: self.resolve_before_unit_change())
        units.changed.connect(lambda _u: self._render())
        self._render()

    def value_in(self) -> Optional[float]:
        """Inches; None only for an optional entry that is empty."""
        return self._value_in

    def set_value_in(self, v: Optional[float]) -> None:
        self._value_in = v
        self._render()

    def _parse(self) -> Optional[float]:
        try:
            value = self._units.from_display(float(self.edit.text()))
            # An entry must remain finite in both display modes.
            return value if math.isfinite(value * MM_PER_INCH) else None
        except ValueError:
            return None

    def _commit(self) -> None:
        # Return emits editingFinished even on unedited, rounded display text.
        # Retyping that same text intentionally still sets the modified flag.
        if not self.edit.isModified():
            return
        if self._optional and not self.edit.text().strip():
            changed = self._value_in is not None
            self._value_in = None
            self._render()
            if changed:
                self.cleared.emit()
            return
        v = self._parse()
        if v is None:
            self._render()
            return
        self._value_in = v
        self._render()
        self.committed.emit(v)

    def resolve_before_unit_change(self) -> None:
        """Runs before the unit switch, while the old factor still applies."""
        if self.edit.isModified():
            self._commit()
            self.edit.setModified(False)

    def _render(self) -> None:
        text = ("" if self._value_in is None
                else self._units.length(self._value_in, sign=False))
        self.edit.setText(text)
        self.edit.setModified(False)
        self.suffix.setText(self._units.suffix)


READBACK_TOL_IN = 1e-9   # LinuxCNC reads 0.5 back as 0.49999999999999994


def same_readback(a, b, tol: float = READBACK_TOL_IN) -> bool:
    """Equal apart from float noise in controller readback.

    Compares numbers, tuples/lists of them, and dataclasses (e.g. ToolEntry)
    field by field; anything else must be equal.
    """
    import dataclasses
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) <= tol
        except (TypeError, ValueError):
            return False
    if isinstance(a, (tuple, list)) and isinstance(b, (tuple, list)):
        return len(a) == len(b) and all(same_readback(x, y, tol) for x, y in zip(a, b))
    if dataclasses.is_dataclass(a) and type(a) is type(b):
        return all(same_readback(getattr(a, f.name), getattr(b, f.name), tol)
                   for f in dataclasses.fields(a))
    return a == b
