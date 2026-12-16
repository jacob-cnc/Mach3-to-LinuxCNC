"""Visual debugging aid: show a short, stable name on every panel and button.

Purpose: let a person and an AI talk about the same on-screen element
("move manual.btn_home under manual.jog") instead of describing pixels.

* ``assign_names(win)`` gives every widget a dotted name built from the
  Python attribute path that holds it (``manual.btn_home``). Widgets kept
  only in a layout get a name from their parent and text
  (``manual.b_set_all``). Names live in the Qt property ``inspectName``;
  ``objectName`` is left alone because stylesheets use it.
* ``InspectOverlay`` draws those names over the window. F12 toggles it.
* ``capture_sheet(win, outdir)`` saves every tab at 1920x1080 with the
  names on, plus ``names.txt`` (name, class, visible text, geometry).

Display only: nothing here reads or writes machine state.
"""

from __future__ import annotations

import json
import os
import re
from typing import Optional

from PyQt5.QtCore import QEvent, QPoint, QRect, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QComboBox,
                             QFrame, QGroupBox, QLabel, QLineEdit, QPlainTextEdit,
                             QAbstractItemView, QTabBar, QTabWidget, QTextEdit, QWidget)

PROP = "inspectName"

# Window attribute -> short prefix. Order is the order names are given.
ROOTS = (
    ("ribbon", "ribbon"), ("tool_change", "toolchange"), ("manual", "manual"),
    ("sim_panel", "panel"), ("run", "run"), ("edit", "edit"), ("tools", "tools"),
    ("offsets", "offsets"), ("probing", "probing"), ("diagnostics", "diag"),
    ("help", "help"),
)

# Kinds that get a fallback name when no attribute holds them.
_FALLBACK = ((QAbstractButton, "b"), (QGroupBox, "box"), (QComboBox, "combo"),
             (QLineEdit, "field"), (QAbstractSpinBox, "spin"), (QAbstractItemView, "view"),
             (QPlainTextEdit, "text"), (QTextEdit, "text"))


# Children Qt builds inside these are implementation detail, not panels.
_QT_INTERNAL = (QAbstractSpinBox, QAbstractItemView, QComboBox, QTabWidget, QTabBar)


def _slug(text: str, words: int = 3) -> str:
    parts = [p for p in re.sub(r"[^a-z0-9]+", " ", text.lower()).split()][:words]
    return "_".join(parts)[:24].rstrip("_")


def name_of(w: QWidget) -> str:
    v = w.property(PROP)
    return v if isinstance(v, str) else ""


# ---------------------------------------------------------------- short codes
# Jacob, 2026-12-16: the overlay shows a short letter+number code (M12) and a
# legend maps codes to elements. Codes are kept in inspect_codes.json and are
# append-only, so "M12" means the same control in every later build.
LETTERS = {"ribbon": "B", "toolchange": "B", "main": "B", "manual": "M", "panel": "S",
           "run": "R", "edit": "E", "tools": "T", "offsets": "O", "probing": "P",
           "diag": "D", "help": "H"}
CODES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inspect_codes.json")
_registry: Optional[dict] = None


def load_codes(path: str = CODES_FILE) -> dict:
    """{letter: {name: number}} from the committed registry ({} if missing)."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _letter(name: str) -> str:
    return LETTERS.get(name.split(".", 1)[0], "X")


def assign_codes(names, registry: Optional[dict] = None) -> dict:
    """{name: code}. Unregistered names get a provisional code marked '*'."""
    global _registry
    if registry is None:
        if _registry is None:
            _registry = load_codes()
        registry = _registry
    out, extra = {}, {}
    for name in sorted(names):
        letter = _letter(name)
        table = registry.get(letter, {})
        if name in table:
            out[name] = f"{letter}{table[name]}"
        else:
            n = max(table.values(), default=0) + 1 + extra.get(letter, 0)
            extra[letter] = extra.get(letter, 0) + 1
            out[name] = f"{letter}{n}*"
    return out


def update_codes(names, path: str = CODES_FILE) -> int:
    """Append codes for names not yet registered; never renumber. Returns how many."""
    registry = load_codes(path)
    added = 0
    for name in sorted(names):
        table = registry.setdefault(_letter(name), {})
        if name not in table:
            table[name] = max(table.values(), default=0) + 1
            added += 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump({k: registry[k] for k in sorted(registry)}, f, indent=1, sort_keys=False)
        f.write("\n")
    global _registry
    _registry = None
    return added


def _walk_attrs(obj, prefix: str, taken: dict, seen: set) -> None:
    """Name the widgets held in ``obj``'s attributes, depth first."""
    for attr, val in sorted(vars(obj).items()):
        if attr.startswith("__"):
            continue
        label = attr.lstrip("_")
        items = []
        if isinstance(val, QWidget):
            items = [(f"{prefix}.{label}", val)]
        elif isinstance(val, (list, tuple)):
            items = [(f"{prefix}.{label}{i}", v) for i, v in enumerate(val)
                     if isinstance(v, QWidget)]
        elif isinstance(val, dict):
            items = [(f"{prefix}.{label}_{_slug(str(k)) or i}", v)
                     for i, (k, v) in enumerate(val.items()) if isinstance(v, QWidget)]
        for name, w in items:
            _claim(w, name, taken, seen, recurse=True)


def _claim(w: QWidget, name: str, taken: dict, seen: set, recurse: bool) -> None:
    if id(w) in seen:
        return
    seen.add(id(w))
    base, n = name, 2
    while name in taken:
        name = f"{base}_{n}"
        n += 1
    taken[name] = w
    w.setProperty(PROP, name)
    # Recurse into our own composite widgets (gui.* classes), not Qt's.
    if recurse and type(w).__module__.startswith("gui."):
        _walk_attrs(w, name, taken, seen)


def _owner_name(w: QWidget) -> str:
    p = w.parentWidget()
    while p is not None:
        n = name_of(p)
        if n:
            return n
        p = p.parentWidget()
    return "main"


def _fallback_text(w: QWidget) -> str:
    if isinstance(w, QGroupBox):
        return w.title().split("(")[0]         # "Cycle (I10 Start...)" -> "Cycle"
    if isinstance(w, QAbstractButton):
        return w.text() or w.toolTip()
    if isinstance(w, QComboBox):
        return w.currentText()
    if isinstance(w, QLineEdit) and w.placeholderText():
        return w.placeholderText()
    return w.accessibleName() or w.toolTip()


def assign_names(win) -> dict:
    """Give stable names; returns {name: widget}. Safe to call again."""
    taken: dict = {}
    seen: set = {id(win)}
    overlay = getattr(win, "inspect_overlay", None)
    if overlay is not None:
        seen.add(id(overlay))
    legend = getattr(win, "inspect_legend", None)
    if legend is not None:
        seen.add(id(legend))
    for attr, prefix in ROOTS:
        root = getattr(win, attr, None)
        if isinstance(root, QWidget):
            _claim(root, prefix, taken, seen, recurse=True)
    # Window-level widgets (message line, display warning, tabs).
    _walk_attrs(win, "main", taken, seen)
    # Panels and controls that no attribute holds: name them by owner + text,
    # in widget-tree order so the names do not change between runs.
    for w in win.findChildren(QWidget):
        if id(w) in seen or isinstance(w, InspectOverlay):
            continue
        if isinstance(w.parentWidget(), _QT_INTERNAL) or w.objectName().startswith("qt_"):
            continue                          # a spin box's editor, a table's header
        for kind, short in _FALLBACK:
            if isinstance(w, kind):
                words = 2 if isinstance(w, QGroupBox) else 3
                slug = _slug(_fallback_text(w), words) or "unnamed"
                _claim(w, f"{_owner_name(w)}.{short}_{slug}", taken, seen, recurse=False)
                break
    return taken


SMALL_AREA = 200 * 200


def _inside_small_named(w: QWidget) -> bool:
    p = w.parentWidget()
    while p is not None:
        if name_of(p) and p.width() * p.height() < SMALL_AREA:
            return True
        p = p.parentWidget()
    return False


def _is_container(w: QWidget) -> bool:
    return isinstance(w, (QGroupBox, QFrame, QTabWidget)) and not isinstance(
        w, (QLabel, QAbstractItemView, QPlainTextEdit, QTextEdit)) or \
        type(w).__module__.startswith("gui.")


class InspectOverlay(QWidget):
    """Transparent layer that outlines named widgets and prints their names."""

    def __init__(self, win) -> None:
        super().__init__(win)
        self.win = win
        self.names: dict = {}
        self.codes: dict = {}
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)
        self.font_ = QFont()
        self.font_.setPixelSize(13)
        self.font_.setBold(True)
        win.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, ev) -> bool:
        if obj is self.win and ev.type() == QEvent.Resize and self.isVisible():
            self.setGeometry(self.win.rect())
        return False

    def set_on(self, on: bool) -> None:
        if on:
            self.names = assign_names(self.win)
            self.codes = assign_codes(self.names)
            self.setGeometry(self.win.rect())
            self.raise_()
            self.show()
            self.update()
        else:
            self.hide()

    def toggle(self) -> bool:
        self.set_on(not self.isVisible())
        return self.isVisible()

    def visible_items(self) -> list:
        """[(name, widget, rect in window coordinates)] for what is on screen.

        Parts inside a small named widget (a DRO entry's edit box, a dial's
        buttons) are left out: the small widget's own name is enough.
        """
        out = []
        for name, w in self.names.items():
            if w is self or not w.isVisible() or w.window() is not self.win:
                continue
            if _inside_small_named(w):
                continue
            if w.visibleRegion().isEmpty():
                continue
            r = QRect(w.mapTo(self.win, QPoint(0, 0)), w.size())
            if r.width() < 4 or r.height() < 4:
                continue
            out.append((name, w, r))
        return out

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setFont(self.font_)
        fm = QFontMetrics(self.font_)
        placed: list = []
        items = self.visible_items()
        # Containers first so control labels sit on top.
        items.sort(key=lambda t: (not _is_container(t[1]), -t[2].width() * t[2].height()))
        for name, w, r in items:
            container = _is_container(w)
            edge = QColor(0, 160, 255) if container else QColor(255, 140, 0)
            p.setPen(QPen(edge, 1, Qt.DashLine if container else Qt.SolidLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r.adjusted(0, 0, -1, -1))
            text = self.codes.get(name, name)
            tw, th = fm.horizontalAdvance(text) + 6, fm.height() + 2
            box = QRect(r.left(), r.top(), tw, th)
            if container:                       # panel names go top-right
                box.moveRight(r.right())
            if box.right() >= self.width():     # keep the whole name on screen
                box.moveRight(self.width() - 1)
            for _ in range(6):                  # step down past labels already drawn
                if not any(box.intersects(b) for b in placed):
                    break
                box.translate(0, th)
            placed.append(box)
            p.fillRect(box, QColor(0, 60, 120, 225) if container else QColor(0, 0, 0, 215))
            p.setPen(edge.lighter(150))
            p.drawText(box.adjusted(3, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, text)
        p.end()


class InspectLegend(QWidget):
    """Shift+F12: a separate window listing the codes on the current tab."""

    def __init__(self, win, overlay: "InspectOverlay") -> None:
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint)
        from PyQt5.QtWidgets import QTableWidget, QVBoxLayout
        self.win, self.overlay = win, overlay
        self.setWindowTitle("Inspect legend")
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(("Code", "Element", "Text"))
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        QVBoxLayout(self).addWidget(self.table)
        self.resize(560, 720)
        win.tabs.currentChanged.connect(lambda _i: self.isVisible() and self.refresh())

    def refresh(self) -> None:
        from PyQt5.QtWidgets import QTableWidgetItem
        if not self.overlay.isVisible():
            self.overlay.set_on(True)
        else:
            self.overlay.set_on(True)            # re-read names for the new tab
        rows = [line.split("\t") for line in describe(self.win, self.overlay)]
        self.table.setRowCount(len(rows))
        for r, (code, name, _cls, _geo, text) in enumerate(rows):
            for c, v in enumerate((code, name, text)):
                self.table.setItem(r, c, QTableWidgetItem(v))
        self.table.resizeColumnsToContents()

    def toggle(self) -> bool:
        if self.isVisible():
            self.hide()
        else:
            self.refresh()
            self.show()
        return self.isVisible()


def install(win) -> InspectOverlay:
    overlay = InspectOverlay(win)
    win.inspect_overlay = overlay
    win.inspect_legend = InspectLegend(win, overlay)
    return overlay


def _update_codes_main() -> int:
    """python -m gui.inspect_overlay --update-codes: register new element names."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from gui.main_window import MainWindow
    from machine.factory import create_backend
    app = QApplication.instance() or QApplication([])
    win = MainWindow(create_backend("offline"), start_timer=False)
    names = assign_names(win)
    added = update_codes(names)
    print(f"{added} new code(s); {len(names)} elements; {CODES_FILE}")
    win.close()
    del app
    return 0


def describe(win, overlay: InspectOverlay) -> list[str]:
    lines = []
    for name, w, r in overlay.visible_items():
        text = _fallback_text(w) if not isinstance(w, QLabel) else w.text()
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text or ""))[:60]
        code = overlay.codes.get(name, "")
        lines.append(f"{code}\t{name}\t{type(w).__name__}\t{r.x()},{r.y()} {r.width()}x{r.height()}"
                     f"\t{text}")
    return sorted(lines, key=lambda l: (l[0], int(re.sub(r"\D", "", l.split("\t")[0]) or 0)))


def capture_sheet(win, outdir: str, settle=None) -> list[str]:
    """Save every tab at 1920x1080 with names on; returns the files written."""
    os.makedirs(outdir, exist_ok=True)
    win.resize(1920, 1080)
    win.show()
    overlay = getattr(win, "inspect_overlay", None) or install(win)
    written = []
    names_txt = []
    for i in range(win.tabs.count()):
        win.tabs.setCurrentIndex(i)
        title = win.tabs.tabText(i)
        (settle or (lambda: QApplication.processEvents()))()
        overlay.set_on(True)                  # names for this tab's widgets
        stem = os.path.join(outdir, f"{i + 1:02d}-{_slug(title)}")
        overlay.set_on(False)
        win.grab().save(stem + "-plain.png")
        overlay.set_on(True)
        QApplication.processEvents()
        path = stem + ".png"
        win.grab().save(path)
        written += [path, stem + "-plain.png"]
        names_txt.append(f"## Tab {i + 1}: {title}  ({os.path.basename(path)})")
        names_txt += describe(win, overlay)
        names_txt.append("")
    overlay.set_on(False)
    txt = os.path.join(outdir, "names.txt")
    with open(txt, "w", encoding="utf-8") as f:
        f.write("code\tname\tclass\tx,y wxh\ttext\n" + "\n".join(names_txt))
    written.append(txt)
    return written


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--update-codes"]:
        sys.exit(_update_codes_main())
    print("usage: python -m gui.inspect_overlay --update-codes", file=sys.stderr)
    sys.exit(2)
