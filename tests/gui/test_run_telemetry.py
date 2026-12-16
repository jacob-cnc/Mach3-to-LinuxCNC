"""Run telemetry cannot survive a lost or stale controller sample."""
from dataclasses import replace

import pytest

from gui.run.run_tab import RunTab
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.interface import Freshness


@pytest.mark.parametrize("state", [ProgramState.PAUSED, ProgramState.RUNNING, ProgramState.STEP_WAIT])
@pytest.mark.parametrize("lost", [False, True])
def test_run_telemetry_recovery(qtbot, mock, tmp_path, state, lost):
    path = tmp_path / "readout.ngc"
    path.write_bytes(b"G21\nM2\n")
    units = UnitState()
    tab = RunTab(mock, units)
    qtbot.addWidget(tab)
    snap = replace(mock.snapshot, program_file=str(path), program_state=state,
                   program_line=2, program_units="G20", current_feed_in_min=10.0, single_block=True,
                   flood_requested=True, spindle_rpm_cmd=900.0)
    tab.update_snapshot(snap)
    assert tab.lbl_units.text() == "G21"
    assert tab.lbl_controller_units.text() == "G20"
    assert tab.listing.extraSelections()
    assert tab.lbl_feed.text() == units.feed(10)
    assert "M8" in tab.lbl_coolant.text()
    bad = replace(snap, connected=False) if lost else replace(snap, freshness=Freshness.STALE)
    tab.update_snapshot(bad)
    assert ("no link" if lost else "stale") in tab.chip_state.text().lower()
    assert "Start" not in tab.chip_state.text()
    assert not tab.listing.extraSelections()
    assert not tab.btn_single.isEnabled()
    assert tab.btn_abort.isEnabled() == bad.connected
    for _ in range(3):
        units.toggle()
        assert tab.lbl_units.text() == "G21"
        assert tab.lbl_controller_units.text() == "--"
        for label in (tab.lbl_feed, tab.lbl_rpm, tab.lbl_line, tab.lbl_elapsed):
            assert label.text() == "--"
        for req, applied, chip in tab.ovr.values():
            assert req.text() == applied.text() == "--"
            assert chip.text() == "unavailable"
        assert "M8" not in tab.lbl_coolant.text()
        assert "manual" in tab.lbl_coolant.text()
    tab.update_snapshot(replace(snap, current_feed_in_min=5.0, program_line=1))
    assert tab.lbl_feed.text() == units.feed(5)
    assert tab.lbl_line.text().startswith("1 of ")
    assert tab.listing.extraSelections()
    assert tab.btn_single.isEnabled() and tab.btn_single.isChecked()
    assert all(app.text() != "--" for _, app, _ in tab.ovr.values())
    assert "M8" in tab.lbl_coolant.text()
    assert not mock.command_log
