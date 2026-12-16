"""Manual panel indicators and controls require current telemetry."""
from dataclasses import replace

import pytest

from gui.manual.manual_tab import ManualTab
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.interface import Freshness


@pytest.mark.parametrize("lost", [False, True])
def test_panel_recovery(qtbot, mock, lost):
    units = UnitState()
    tab = ManualTab(mock, units, None)
    qtbot.addWidget(tab)
    snap = replace(mock.snapshot, program_state=ProgramState.RUNNING,
                   program_file="old.ngc", program_line=17, single_block=True)
    tab.update_snapshot(snap)
    assert "17" in tab.lbl_program.text()
    bad = replace(snap, connected=False) if lost else replace(snap, freshness=Freshness.STALE)
    tab.update_snapshot(bad)
    for _ in range(2):
        units.toggle()
        assert "unavailable" in tab.lbl_program.text()
        assert "old.ngc" not in tab.lbl_program.text()
        assert tab.chip_prog.text() == "UNKNOWN"
        assert "unavailable" in tab.lbl_per_count.text()
        for button in (tab.btn_single, tab.btn_incr, tab.btn_vel):
            assert not button.isEnabled()
            assert not button.isChecked()
        for req, applied, chip in tab.ovr.values():
            assert req.text() == applied.text() == "--"
            assert chip.text() == "unavailable"
        for label in (*tab.wheel_vel, *tab.wheel_counts):
            assert label.text() == "--"
    tab.update_snapshot(replace(snap, program_line=21))
    assert "21" in tab.lbl_program.text()
    assert tab.chip_prog.text() == "RUNNING"
    assert tab.btn_single.isEnabled() and tab.btn_single.isChecked()
    assert tab.btn_incr.isChecked() != tab.btn_vel.isChecked()
    assert all(app.text() != "--" for _, app, _ in tab.ovr.values())
    assert not mock.command_log


@pytest.mark.parametrize("held", [False, True])
def test_touch_off_cannot_transfer_to_new_work_system(qtbot, mock, clock, held):
    from PyQt5.QtCore import Qt
    from tests.conftest import ready

    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    tab.update_snapshot(ready(mock, clock))
    tab.touch_entries[0].set_value_in(0.375)
    button = tab.touch_buttons[0]
    assert button.isEnabled()
    if held:
        qtbot.mousePress(button, Qt.LeftButton)
    assert mock.select_wcs("G55").ok
    newer = mock.poll()
    assert newer.active_wcs == "G55"
    if held:
        tab.update_snapshot(newer)
        qtbot.mouseRelease(button, Qt.LeftButton)
    else:
        button.click()
    assert mock.poll().offsets.wcs == newer.offsets.wcs
    tab.update_snapshot(mock.snapshot)
    button.click()
    assert mock.poll().offsets.wcs[1][0] == newer.axes[0].machine_in - 0.375


def test_touch_off_rechecks_only_the_selected_axis(qtbot, mock, clock):
    from tests.conftest import ready

    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    tab.update_snapshot(ready(mock, clock))
    assert mock.set_work_offset("G54", {1: 0.25}).ok
    mock.poll()
    assert not tab._touch_off(1).ok
    assert tab._touch_off(0).ok
    assert mock.poll().offsets.wcs[0][1] == 0.25
