"""Inspect overlay (gui/inspect_overlay.py): stable element names, F12 toggle,
and the one-command screenshot sheet. Display only: no machine commands."""

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from gui.inspect_overlay import assign_names, capture_sheet, name_of
from tests.gui.test_keyboard import shown  # noqa: F401
from tests.gui.test_main_window import win  # noqa: F401


def test_names_are_unique_and_come_from_attributes(win):
    names = assign_names(win)
    assert len(names) == len(set(names))
    assert name_of(win.manual.btn_home) == "manual.btn_home"
    assert name_of(win.ribbon.btn_estop) == "ribbon.btn_estop"
    assert name_of(win.run) == "run"
    assert all(n and " " not in n for n in names)


def test_names_are_stable_between_windows(win, qtbot):
    from gui.main_window import MainWindow
    first = sorted(assign_names(win))
    other = MainWindow(win.backend, start_timer=False)
    qtbot.addWidget(other)
    assert sorted(assign_names(other)) == first


def test_f12_toggles_the_overlay_without_commands(shown):
    seen = []
    shown.backend.add_log_listener(lambda *a: seen.append(a))
    assert not shown.inspect_overlay.isVisible()
    QTest.keyClick(QApplication.focusWidget() or shown, Qt.Key_F12)
    QApplication.processEvents()
    assert shown.inspect_overlay.isVisible()
    assert shown.inspect_overlay.visible_items()
    QTest.keyClick(QApplication.focusWidget() or shown, Qt.Key_F12)
    assert not shown.inspect_overlay.isVisible()
    assert seen == []


def test_sheet_writes_every_tab_and_a_name_list(win, tmp_path):
    files = capture_sheet(win, str(tmp_path))
    pngs = [f for f in files if f.endswith(".png") and not f.endswith("-plain.png")]
    assert len(pngs) == win.tabs.count()
    assert len([f for f in files if f.endswith("-plain.png")]) == win.tabs.count()
    text = (tmp_path / "names.txt").read_text(encoding="utf-8")
    assert "manual.btn_home" in text and "## Tab 8" in text
    assert not win.inspect_overlay.isVisible()
