"""Run tab reports spindle command only. No measured speed channel exists."""
from dataclasses import replace

from gui.run.run_tab import RunTab
from gui.unit_state import UnitState
from machine.interface import Freshness


def test_run_spindle_command(qtbot, mock):
    tab = RunTab(mock, UnitState())
    qtbot.addWidget(tab)
    snap = replace(mock.snapshot, spindle_rpm_cmd=1200.0, spindle_dir=1)
    for state, expected in (
        (snap, "1200 rpm cmd"),
        (replace(snap, freshness=Freshness.STALE), "--"),
        (replace(snap, connected=False), "--"),
        (replace(snap, spindle_rpm_cmd=0.0, spindle_dir=0), "0 rpm cmd"),
    ):
        tab.update_snapshot(state)
        assert tab.lbl_rpm.text() == expected
    assert not mock.command_log
