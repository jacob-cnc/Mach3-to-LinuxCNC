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


def test_manual_draft_and_forward_availability(mock, clock, qtbot):
    tab = ManualTab(mock, UnitState())
    qtbot.addWidget(tab)
    idle = ready(mock, clock)
    tab.mdi_line.setText("G21")
    before = len(mock.command_log)
    for blocked in (replace(idle, connected=False), replace(idle, freshness=Freshness.STALE),
                    replace(idle, probe_busy=True), replace(idle, tool_change_request=2),
                    *(replace(idle, program_state=state) for state in (
                        ProgramState.RUNNING, ProgramState.PAUSED,
                        ProgramState.STEP_WAIT, ProgramState.FAULTED))):
        tab.update_snapshot(blocked)
        assert not tab.btn_forward.isEnabled() and tab.btn_forward.toolTip()
        assert tab.btn_spindle_stop.isEnabled()
        assert not tab.btn_send.isEnabled() and tab.btn_send.toolTip()
        assert tab.mdi_line.isEnabled()
        tab.btn_forward.click()
        tab.btn_send.click()
        with qtbot.waitSignal(tab.message) as event:
            tab.mdi_line.returnPressed.emit()
        assert event.args == [tab.btn_send.toolTip(), "error"]
    tab.update_snapshot(replace(idle, axes=tuple(replace(a, homed=False) for a in idle.axes)))
    assert not tab.btn_send.isEnabled() and "not homed" in tab.btn_send.toolTip()
    tab.update_snapshot(idle)
    assert tab.btn_send.isEnabled() and not tab.btn_send.toolTip()
    assert tab.btn_forward.isEnabled() and not tab.btn_forward.toolTip()
    assert tab.mdi_line.text() == "G21" and not tab.mdi_history.count()
    assert len(mock.command_log) == before
    tab.btn_send.click()
    assert len(mock.command_log) == before + 1 and tab.mdi_history.count() == 1
