"""GUI tests (pytest-qt, offscreen). Time is driven by a fake clock."""

import os

import pytest

from gui.main_window import MainWindow
from machine.cycle import ProgramState
from machine.interface import OperatingMode
from machine.mock_backend import MockBackend
from machine.units import DisplayUnits

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "..", "examples",
                       "demo_pocket_outline.ngc")


@pytest.fixture
def win(qtbot, clock):
    backend = MockBackend(clock=clock)
    w = MainWindow(backend, start_timer=False)
    qtbot.addWidget(w)
    return w


def step(win, clock, seconds, dt=0.02):
    for _ in range(int(round(seconds / dt))):
        clock.advance(dt)
        win.tick()


def make_ready(win, clock):
    b = win.backend
    assert b.estop_reset().ok and b.machine_on().ok and b.home_all().ok
    step(win, clock, 1.2)


def test_starts_offline_in_inches_with_persistent_banner(win):
    assert win.units.units is DisplayUnits.INCH
    assert "OFFLINE MOCK" in win.ribbon.banner.text()
    assert win.ribbon.banner.isVisibleTo(win)
    assert win.ribbon.btn_in.isChecked()
    assert win.sim_panel is not None


def test_metric_display_changes_labels_only(win, clock):
    make_ready(win, clock)
    win.sim_panel.knob.setCurrentIndex(1)          # throw 2 = 0.001 in/count
    step(win, clock, 0.3)
    assert win.manual.lbl_per_count.text() == "0.001 in per count"
    log_before = len(win.backend.command_log)
    pos_before = win.backend.snapshot.axes[0].machine_in
    win.ribbon.btn_mm.click()
    step(win, clock, 0.05)
    assert win.manual.lbl_per_count.text() == "0.0254 mm per count"
    assert len(win.backend.command_log) == log_before          # no command issued
    assert win.backend.snapshot.program_units == "G20"          # interpreter untouched
    assert win.backend.snapshot.axes[0].machine_in == pos_before
    # Physical scale unchanged: 10 counts still move 0.010 in.
    win.backend.panel_turn(0, 10)
    step(win, clock, 1.0)
    assert win.backend.snapshot.axes[0].machine_in - pos_before == pytest.approx(0.010)
    assert win.ribbon.dro["X"].text() == "+0.254"


def test_sim_panel_buttons_jog_and_dro_follows(win, clock, qtbot):
    make_ready(win, clock)
    win.sim_panel.knob.setCurrentIndex(2)          # 0.01 in/count
    step(win, clock, 0.3)
    btn = win.sim_panel.findChild(type(win.ribbon.btn_in), "wheelY+10")
    btn.click()
    step(win, clock, 1.5)
    assert win.ribbon.dro["Y"].text() == "+0.1000"
    assert win.manual.wheel_counts[1].text() == "+10"


def test_start_without_program_is_refused(win, clock):
    make_ready(win, clock)
    b = win.backend
    b.panel_buttons(start=True)
    step(win, clock, 0.1)
    b.panel_buttons(start=False)
    step(win, clock, 0.05)
    assert "no program loaded" in win.manual.lbl_start_gate.text()
    assert b.snapshot.program_state is ProgramState.IDLE


def test_validated_start_runs_once_and_edit_blocks_restart(win, clock):
    make_ready(win, clock)
    b = win.backend
    assert b.mdi("G0 X2 Y2 Z-1").ok        # clear of the Z-top home before zeroing
    step(win, clock, 8.0)
    for axis in range(3):
        assert b.touch_off(axis, 0.0).ok
    assert win.edit.open_file(EXAMPLE)
    assert win.edit.load_to_controller().ok
    b.panel_buttons(start=True)
    step(win, clock, 0.1)
    b.panel_buttons(start=False)
    step(win, clock, 0.1)
    assert b.snapshot.program_state is ProgramState.RUNNING
    assert [r.command for _, r, _ in b.command_log].count("run_program") == 1
    assert not win.edit.buttons["load"].isEnabled()             # never replace running
    b.abort()
    step(win, clock, 0.5)
    # Edit after load: the next Start is refused until saved and reloaded.
    win.edit.editor.appendPlainText("(edited)")
    b.panel_buttons(start=True)
    step(win, clock, 0.1)
    b.panel_buttons(start=False)
    step(win, clock, 0.05)
    assert "unsaved or unloaded edits" in win.manual.lbl_start_gate.text()


def test_edit_invalidates_preview_and_needs_save_to_load(win, tmp_path):
    p = tmp_path / "x.ngc"
    p.write_text("G20\nG1 X1 F10\n")
    ed = win.edit
    ed.open_file(str(p))
    ed.build_preview()
    assert ed.preview_current()
    ed.editor.appendPlainText("G1 Y1")
    assert not ed.preview_current()
    assert "out of date" in ed.preview.chip.text()
    assert ed.load_to_controller() is None                     # unsaved
    ed.editor.undo()
    assert ed.text() == "G20\nG1 X1 F10\n"
    assert ed.save_to(str(p))
    assert ed.load_to_controller().ok


def test_ambiguous_units_flagged(win, tmp_path):
    p = tmp_path / "u.ngc"
    p.write_text("G1 X1 F10\n")
    win.edit.open_file(str(p))
    assert "ambiguous" in win.edit.chip_units.text()


def test_length_entry_resolves_edit_before_unit_switch(win):
    entry = win.manual.touch_entries[0]
    entry.edit.setText("1.5")
    entry.edit.setModified(True)
    win.units.set_units(DisplayUnits.MM)          # typed text was inches
    assert entry.value_in() == pytest.approx(1.5)
    assert entry.edit.text() == "38.100"


def test_probe_status_follows_the_device(win, clock):
    step(win, clock, 0.05)
    chip = win.manual.probe_rows["I12"]
    assert chip.text() == "not installed"
    win.sim_panel.chk["I12"].setChecked(True)
    step(win, clock, 0.05)
    assert chip.text() == "ready, no contact"


def test_disconnect_shows_lock(win, clock):
    make_ready(win, clock)
    win.sim_panel.chk["link"].setChecked(True)
    step(win, clock, 0.05)
    assert win.ribbon.chip_link.text() == "NO LINK"
    assert "Commands locked" in win.manual.lbl_start_gate.text()


def test_sim_window_has_no_simulated_panel(qtbot):
    from machine.factory import create_backend
    w = MainWindow(create_backend("sim"), start_timer=False)
    qtbot.addWidget(w)
    assert w.sim_panel is None
    assert w.backend.mode is OperatingMode.SIM
    assert "SIMULATION" in w.ribbon.banner.text()
    assert w.ribbon.chip_link.text() == "NO LINK"


def test_diagnostics_lists_every_register_row(win):
    from machine.signals import SIGNALS
    assert win.diagnostics.table.rowCount() == len(SIGNALS)


def test_cli_requires_mode_and_live_confirmation(capsys):
    from gui.app import main, parse_args
    with pytest.raises(SystemExit):
        parse_args([])
    assert main(["--mode", "live"]) == 2


def test_mode_picker_offers_offline_and_sim_only(qtbot):
    from gui.mode_picker import ModePicker
    from PyQt5.QtWidgets import QPushButton
    dlg = ModePicker()
    qtbot.addWidget(dlg)
    names = {b.objectName() for b in dlg.findChildren(QPushButton)}
    assert names == {"pick_offline", "pick_sim"}
    dlg.findChild(QPushButton, "pick_sim").click()
    assert dlg.choice == "sim"


def test_cli_rejects_mode_and_picker_together():
    from gui.app import parse_args
    with pytest.raises(SystemExit):
        parse_args(["--mode", "offline", "--choose-mode"])
    assert parse_args(["--choose-mode"]).mode is None


def test_window_matches_lathe_screen():
    from gui.main_window import LIVE_SCREEN_SIZE, lathe_window_plan
    assert LIVE_SCREEN_SIZE == (1920, 1080)                 # lathe 16:9 FHD
    assert lathe_window_plan(1920, 1040) == "maximize"      # lathe panel
    assert lathe_window_plan(1366, 768) == "maximize"
    assert lathe_window_plan(2560, 1400) == "pinned"
    assert lathe_window_plan(3840, 2100) == "pinned"


def test_pinned_window_is_fixed_1920x1080(qtbot, monkeypatch):
    from PyQt5.QtCore import QRect
    from gui import main_window as mw
    w = MainWindow(MockBackend(), start_timer=False)
    qtbot.addWidget(w)

    class FakeScreen:
        def availableGeometry(self):
            return QRect(0, 0, 2560, 1400)
    monkeypatch.setattr(w, "screen", lambda: FakeScreen())
    mw.show_at_lathe_size(w)
    fg = w.frameGeometry()
    assert (fg.width(), fg.height()) == (1920, 1080)
    assert w.minimumSize() == w.maximumSize()               # cannot be resized


def test_every_tab_fits_the_lathe_screen(win, clock, tmp_path):
    """No page or state may push the window past 1920x1080 (lathe screen)."""
    from gui.main_window import LIVE_SCREEN_SIZE
    long = tmp_path / ("very_long_directory_name_" * 8)
    long.mkdir()
    p = long / "a_program_with_a_long_name.ngc"
    p.write_text("G20\nG1 X1 F10\n")
    make_ready(win, clock)
    win.edit.open_file(str(p))
    win.edit.load_to_controller()
    step(win, clock, 0.1)
    from PyQt5.QtWidgets import QApplication
    w, h = LIVE_SCREEN_SIZE
    win.resize(w, h)
    win.show()
    for i in range(win.tabs.count()):           # polish every page at real style
        win.tabs.setCurrentIndex(i)
        QApplication.processEvents()
        step(win, clock, 0.05)
    QApplication.processEvents()
    assert (win.width(), win.height()) == (w, h), _width_report(win)


def _width_report(win) -> str:
    """Which pages and labels are too wide (for CI runners we cannot see)."""
    from PyQt5.QtGui import QFontInfo
    from PyQt5.QtWidgets import QApplication, QLabel
    app = QApplication.instance()
    f = app.font()
    lines = [f"window {win.width()}x{win.height()}",
             f"font {QFontInfo(f).family()} {f.pointSizeF()}pt {f.pixelSize()}px "
             f"dpi {app.primaryScreen().logicalDotsPerInch()} "
             f"x-width {win.fontMetrics().horizontalAdvance('x')}"]
    for i in range(win.tabs.count()):
        lines.append(f"page {win.tabs.tabText(i)} min {win.tabs.widget(i).minimumSizeHint().width()}")
    wide = sorted(((lb.minimumSizeHint().width(), lb.text()[:50]) for lb in win.findChildren(QLabel)),
                  reverse=True)[:8]
    lines += [f"label {m}: {t!r}" for m, t in wide]
    return "\n".join(lines)


def test_bundled_fonts_are_loaded(win):
    from PyQt5.QtGui import QFontInfo
    from gui.colors import FONTS
    from gui.fonts import load_bundled_fonts
    fams = load_bundled_fonts()
    assert FONTS["ui_family"] in fams and FONTS["mono_family"] in fams
    from PyQt5.QtGui import QFont
    assert QFontInfo(QFont(FONTS["ui_family"])).family() == FONTS["ui_family"]


def test_reserved_selector_throws_in_the_gui(win, clock):
    """Review C: blank throws 5-6 lock the wheels and block a new Start."""
    from gui.start_gate import validate_start
    from gui.edit.edit_tab import EditorStatus
    make_ready(win, clock)
    sp = win.sim_panel
    sp.knob.setCurrentIndex(sp.knob.findText("Throw 5 (unassigned)"))
    sp.rapid.setCurrentIndex(sp.rapid.findText("Throw 6 (unassigned)"))
    step(win, clock, 0.5)
    p = win.backend.snapshot.panel
    assert p.knob_state == "reserved" and p.rapid_state == "reserved"
    assert "unassigned position" in win.manual.lbl_per_count.text()
    assert win.manual.ovr["rapid"][2].text() == "unassigned position: Start blocked"
    ed = EditorStatus(loaded_path="x.ngc", dirty=False, preview_current=True, units_declared=True)
    s = win.backend.snapshot
    assert "rapid selector on an unassigned position" in validate_start(
        s.__class__(**{**s.__dict__, "program_file": "x.ngc"}), ed)


def test_touch_off_buttons_wait_for_rest(win, clock):
    make_ready(win, clock)
    assert win.backend.mdi("G0 X5").ok
    step(win, clock, 0.1)
    assert not any(b.isEnabled() for b in win.manual.touch_buttons)
    assert "moving" in win.manual.touch_buttons[0].toolTip()
    step(win, clock, 10.0)
    assert all(b.isEnabled() for b in win.manual.touch_buttons)


# -- P4.8 mode, position and jog row ---------------------------------------

def test_dro_is_dimmed_and_labelled_when_data_stops(win, clock):
    from gui.colors import COLORS
    make_ready(win, clock)
    r = win.ribbon
    x = r.dro["X"].text()
    assert r.dro_caption.text() == "WORK"
    assert COLORS["text_primary"] in r.dro["X"].styleSheet()
    win.backend.inject_stale(True)
    step(win, clock, 0.1)
    assert r.dro["X"].text() == x                             # last pose kept
    assert "STALE" in r.dro_caption.text() and "last received" in r.dro_caption.text()
    assert COLORS["text_disabled"] in r.dro["X"].styleSheet()
    assert r.lbl_feed.text() == "F  --" and "--" in r.lbl_rpm.text()   # rates not kept
    win.backend.inject_stale(False)
    win.backend.disconnect()
    step(win, clock, 0.1)
    assert "NO LINK" in r.dro_caption.text()
    assert "no link" in r.dro["X"].toolTip()
    win.units.set_units(DisplayUnits.MM)                      # a unit switch keeps the label
    assert "NO LINK" in r.dro_caption.text()
    assert COLORS["text_disabled"] in r.dro["X"].styleSheet()
    win.units.set_units(DisplayUnits.INCH)
    win.backend.reconnect()
    step(win, clock, 0.1)
    assert r.dro_caption.text() == "WORK"
    assert COLORS["text_primary"] in r.dro["X"].styleSheet()
    assert "--" not in r.lbl_rpm.text()


def test_inch_and_mm_dro_show_the_same_position(win, clock):
    make_ready(win, clock)
    assert win.backend.mdi("G53 G0 X1.2345 Y-0.5 Z-1").ok
    step(win, clock, 6.0)
    r = win.ribbon
    inch = [float(r.dro[a].text().split()[0]) for a in "XYZ"]
    win.units.set_units(DisplayUnits.MM)
    mm = [float(r.dro[a].text().split()[0]) for a in "XYZ"]
    s = win.backend.snapshot
    for i, a in enumerate(s.axes):
        assert inch[i] == pytest.approx(a.work_in, abs=5e-5)
        assert mm[i] == pytest.approx(a.work_in * 25.4, abs=5e-4)
    assert s.program_units == "G20" and win.ribbon.chip_gunits.text() == "G20"


def test_held_panel_button_is_released_when_the_window_deactivates(win, clock):
    from PyQt5.QtCore import QEvent
    from PyQt5.QtWidgets import QApplication
    p = win.sim_panel
    p.btn_start.setDown(True)
    p.btn_start.pressed.emit()
    step(win, clock, 0.05)
    assert win.backend.snapshot.panel.start_pressed
    QApplication.sendEvent(win, QEvent(QEvent.ActivationChange))
    step(win, clock, 0.05)
    assert not win.backend.snapshot.panel.start_pressed
    assert not p.btn_start.isDown()
