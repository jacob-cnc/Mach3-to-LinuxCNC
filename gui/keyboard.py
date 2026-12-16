"""Keyboard policy for the mill GUI.

The machine is run from the panel: Start, Pause, the jog wheels and the
selectors are hardware, and the keyboard is for typing (MDI, the editor,
tool and offset values). So the keyboard is deliberately weak:

* **Esc aborts** (program, MDI and jog), as in LinuxCNC's own screens. Abort
  only stops things; it never starts motion. It is a window-wide shortcut, so
  it works whichever field has focus. It does not replace the E-stop.
* **No key moves an axis.** There is no keyboard jog; arrow keys only move
  the text cursor or a spin box. Jogging is the panel wheels' job (contract B).
* **No command button takes keyboard focus**, so a stray Space or Enter can
  never press Home, Set, Machine On, Load or Abort for you. Buttons are
  pressed with the touchscreen or mouse.
* **Navigation only**: Ctrl+1 to Ctrl+8 select a tab in order; F1 opens Help.
* **F12** toggles the inspect overlay (element names); display only.

The E-stop has no key: it is the hardwired chain, plus the on-screen button.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QAbstractButton, QShortcut, QWidget

KEYS = (
    ("Esc", "Abort the program, MDI or jog (stops; never starts motion)"),
    ("Ctrl+1 … Ctrl+8", "Select a tab, left to right"),
    ("F1", "Open Help"),
    ("F12", "Inspect: show or hide short element codes such as M12 (for layout notes)"),
    ("Shift+F12", "Inspect legend: list what each code on this tab is"),
    ("Ctrl+O / Ctrl+S / Ctrl+F", "Edit tab: open, save, find"),
    ("Enter", "MDI: send the typed command (MDI field only)"),
)


def unfocus_buttons(root: QWidget) -> int:
    """Take keyboard focus away from every button under ``root``."""
    n = 0
    for b in root.findChildren(QAbstractButton):
        if b.focusPolicy() != Qt.NoFocus:
            b.setFocusPolicy(Qt.NoFocus)
            n += 1
    return n


def install(win) -> list[QShortcut]:
    """Install the policy on a MainWindow; returns the shortcuts made."""
    unfocus_buttons(win)
    win.tabs.tabBar().setFocusPolicy(Qt.NoFocus)
    made = []

    def add(seq, slot):
        sc = QShortcut(QKeySequence(seq), win)
        sc.setContext(Qt.WindowShortcut)
        sc.setAutoRepeat(False)
        sc.activated.connect(slot)
        made.append(sc)

    def abort():
        r = win.backend.abort()
        win.show_message(f"Esc: abort {r.status.value}" + (f" - {r.reason}" if r.reason else ""),
                         "ok" if r.ok else "error")

    add(Qt.Key_Escape, abort)
    for i in range(min(8, win.tabs.count())):
        add(Qt.CTRL + Qt.Key_1 + i, lambda i=i: win.tabs.setCurrentIndex(i))
    add(Qt.Key_F1, lambda: win.tabs.setCurrentWidget(win.help))
    overlay = getattr(win, "inspect_overlay", None)
    if overlay is not None:
        add(Qt.Key_F12, overlay.toggle)
        add(Qt.SHIFT + Qt.Key_F12, win.inspect_legend.toggle)
    return made
