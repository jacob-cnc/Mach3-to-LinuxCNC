"""Manual display using synthetic states and a mock backend only."""
from dataclasses import replace

from gui.manual.manual_tab import ManualTab
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.interface import Freshness
from tests.conftest import ready


def test_manual_touch_state_matrix(mock, clock, qtbot):
    tab = ManualTab(mock, UnitState())
    qtbot.addWidget(tab)
    idle = ready(mock, clock)
    initial = len(mock.command_log)
    for state in (ProgramState.RUNNING, ProgramState.PAUSED,
                  ProgramState.STEP_WAIT, ProgramState.FAULTED):
        tab.update_snapshot(replace(idle, program_state=state, fault_reason=""))
        assert all(not b.isEnabled() and b.toolTip() for b in tab.touch_buttons)
        assert "locked" in tab.lbl_jog_block.text().lower()
    for blocked in (replace(idle, connected=False),
                    replace(idle, freshness=Freshness.STALE),
                    replace(idle, probe_busy=True),
                    replace(idle, tool_change_request=2)):
        tab.update_snapshot(blocked)
        assert all(not b.isEnabled() for b in tab.touch_buttons)
    tab.update_snapshot(idle)
    assert len(tab.touch_buttons) == 3
    assert all(b.isEnabled() and not b.toolTip() for b in tab.touch_buttons)
    assert len(mock.command_log) == initial


def test_forward_only_manual_buttons(mock, qtbot):
    from PyQt5.QtWidgets import QPushButton
    from gui.help.gcode_reference import mock_simulates
    assert not mock_simulates("M4")
    tab = ManualTab(mock, UnitState())
    qtbot.addWidget(tab)
    labels = {button.text() for button in tab.findChildren(QPushButton)}
    assert "FWD" in labels and "Stop" in labels and "REV" not in labels
