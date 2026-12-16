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
    assert "manual.btn_send" in text and "## Tab 8" in text and "\tmanual.btn_send\t" in text
    assert not win.inspect_overlay.isVisible()


def test_every_element_has_a_registered_code(win):
    """New widgets need codes: run `python -m gui.inspect_overlay --update-codes`."""
    from gui.inspect_overlay import assign_codes
    codes = assign_codes(assign_names(win))
    missing = sorted(n for n, c in codes.items() if c.endswith("*"))
    assert not missing, missing
    assert len(set(codes.values())) == len(codes)
    assert codes["manual.btn_home"].startswith("M")
    assert codes["ribbon.btn_estop"].startswith("B")


def test_codes_are_append_only(tmp_path):
    from gui.inspect_overlay import assign_codes, load_codes, update_codes
    path = str(tmp_path / "codes.json")
    update_codes(["manual.b", "manual.c"], path)
    before = load_codes(path)
    update_codes(["manual.a", "manual.b", "run.x"], path)
    after = load_codes(path)
    assert after["M"]["manual.b"] == before["M"]["manual.b"]
    assert after["M"]["manual.c"] == before["M"]["manual.c"]
    assert after["M"]["manual.a"] == 3 and after["R"]["run.x"] == 1
    assert assign_codes(["manual.z"], after)["manual.z"] == "M4*"


def test_overlay_draws_codes_and_legend_lists_them(shown):
    shown.inspect_legend.toggle()
    assert shown.inspect_overlay.isVisible()
    t = shown.inspect_legend.table
    codes = {t.item(r, 0).text() for r in range(t.rowCount())}
    assert shown.inspect_overlay.codes["manual.btn_send"] in codes
    shown.inspect_legend.toggle()
    assert not shown.inspect_legend.isVisible()
