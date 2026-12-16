"""GUI change batch 1 (Jacob, 2026-12-16): collapsible Manual sections, Homing
and Spindle split, runtime items on Run, work offset and spindle in the ribbon."""

from dataclasses import replace

from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QGroupBox

from gui.components.widgets import Section
from gui.manual.manual_tab import ManualTab
from gui.unit_state import UnitState
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401


def titles(tab):
    return [b.title() for b in tab.findChildren(QGroupBox)]


def test_manual_holds_setup_work_only(qtbot, mock):
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    text = " ".join(titles(tab))
    assert "Cycle" not in text and "Overrides" not in text
    assert any(t.endswith("Homing") for t in titles(tab))
    assert any(t.endswith("Spindle") for t in titles(tab))
    for attr in ("ovr", "lamp_start", "btn_single", "lbl_program"):
        assert not hasattr(tab, attr), attr
    assert all(s.collapsible for s in tab.findChildren(Section))


def test_title_click_collapses_and_restores(qtbot, mock):
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    tab.show()
    sec = tab.sec_mdi
    assert tab.btn_send.isVisibleTo(tab)
    QTest.mouseClick(sec, Qt.LeftButton, pos=QPoint(40, 8))
    assert sec.collapsed and not tab.btn_send.isVisibleTo(tab)
    assert sec.title().startswith("▸")
    QTest.mouseClick(sec, Qt.LeftButton, pos=QPoint(40, 8))
    assert not sec.collapsed and tab.btn_send.isVisibleTo(tab)
    assert not mock.command_log


def test_homing_folds_once_homed_and_unfolds_on_a_limit(win, clock):
    m = win.manual
    step(win, clock, 0.05)
    assert not m.sec_homing.collapsed
    make_ready(win, clock)
    assert m.sec_homing.collapsed
    m.sec_homing.set_collapsed(False)              # operator choice is kept
    step(win, clock, 0.1)
    assert not m.sec_homing.collapsed
    s = win.backend.snapshot
    axes = (replace(s.axes[0], on_limit=True),) + tuple(s.axes[1:])
    m.sec_homing.set_collapsed(True)
    m.update_snapshot(replace(s, axes=axes))
    assert not m.sec_homing.collapsed


def test_run_shows_overrides_lamps_and_start_result(win, clock):
    make_ready(win, clock)
    r = win.run
    assert set(r.ovr) == {"feed", "spindle", "rapid"}
    assert r.ovr["feed"][1].text().strip() == "100 %"
    assert r.lamp_start.text() == "START"
    r.set_start_gate_text("Start refused: test", "error")
    assert r.lbl_start_gate.text() == "Start refused: test"


def test_ribbon_shows_work_offset_and_spindle(win, clock):
    make_ready(win, clock)
    rb = win.ribbon
    assert rb.chip_wcs.text() == win.backend.snapshot.active_wcs
    off = win.backend.snapshot.offsets
    expect = win.units.length(off.wcs[off.active_index][0])
    assert rb.lbl_wcs_values.text().splitlines()[0] == f"X {expect}"
    assert rb.lbl_spindle.text() == "OFF"
    assert win.backend.spindle(1, 12000).ok
    step(win, clock, 0.2)
    assert rb.lbl_spindle.text() == "12000 rpm FWD"


def test_set_z_hint_without_tool_length(qtbot, mock):
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    s = mock.snapshot
    tab.update_snapshot(replace(s, tool=0))
    assert "no tool length" in tab.lbl_touch_hint.text()
    tab.update_snapshot(replace(s, tool=1, offsets=replace(s.offsets, tool_length_in=1.0)))
    assert tab.lbl_touch_hint.text() == ""


def test_jog_mode_shown_by_button_border_not_a_chip(qtbot, mock):
    # Jacob 2026-12-16: remove M10, mark the active jog mode on M5/M9 instead.
    from machine.jog import JogMode
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    assert not hasattr(tab, "chip_pending")
    tab._show_jog_mode(JogMode.INCREMENTAL, None)
    assert tab.btn_incr.property("jogState") == "active"
    assert tab.btn_vel.property("jogState") == ""
    assert "solid" in tab.btn_incr.styleSheet().split("QPushButton:checked")[0]
    tab._show_jog_mode(JogMode.INCREMENTAL, JogMode.VELOCITY)
    assert tab.btn_vel.property("jogState") == "pending"
    assert "dashed" in tab.btn_vel.styleSheet()


def test_jog_refresh_keeps_help_without_restyling(qtbot, mock, monkeypatch):
    from machine.jog import JogMode
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    tab._show_jog_mode(JogMode.INCREMENTAL, None)
    calls = []
    for button in (tab.btn_incr, tab.btn_vel):
        monkeypatch.setattr(button, "setStyleSheet", calls.append)
    tab._show_jog_mode(JogMode.INCREMENTAL, None)
    assert tab.btn_vel.toolTip() == "Jog mode"
    tab.btn_incr.setEnabled(False)
    tab.btn_incr.setToolTip("No link")
    tab._show_jog_mode(JogMode.INCREMENTAL, None)
    assert tab.btn_incr.toolTip() == "No link"
    tab.btn_incr.setEnabled(True)
    tab._show_jog_mode(JogMode.INCREMENTAL, None)
    assert tab.btn_incr.toolTip() == "Active jog mode"
    assert not calls
    tab._show_jog_mode(JogMode.INCREMENTAL, JogMode.VELOCITY)
    assert len(calls) == 1 and "dashed" in calls[0]


def test_collapsed_section_shrinks_to_its_title(qtbot, mock):
    # Jacob 2026-12-16: the whole bubble collapses, even a stretched one (M27).
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    tab.resize(1900, 900)
    tab.show()
    tab.sec_mdi.set_collapsed(True)
    assert tab.sec_mdi.maximumHeight() == Section.COLLAPSED_PX
    tab.sec_mdi.set_collapsed(False)
    assert tab.sec_mdi.maximumHeight() > 10000
    assert tab.mdi_history.height() == 140
