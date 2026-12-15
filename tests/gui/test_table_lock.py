"""Table locks must update even when the spindle and table have not changed."""
from dataclasses import replace

from gui.tools.tools_tab import ToolsTab
from gui.unit_state import UnitState
from machine.interface import Freshness
from tests.conftest import ready


def test_pending_change_and_probe_disable_writes(qtbot, mock, clock):
    tab = ToolsTab(mock, UnitState())
    qtbot.addWidget(tab)
    idle = ready(mock, clock)
    tab.update_snapshot(idle)
    tab.spin_number.setValue(1)
    before = len(mock.command_log)
    for state in (replace(idle, tool_change_request=1), replace(idle, probe_busy=True),
                  replace(idle, connected=False), replace(idle, freshness=Freshness.STALE)):
        tab.update_snapshot(state)
        for button in (tab.btn_save, tab.btn_delete):
            assert not button.isEnabled() and button.toolTip()
            button.click()
        tab.update_snapshot(idle)
        for button in (tab.btn_save, tab.btn_delete):
            assert button.isEnabled() and not button.toolTip()
    assert len(mock.command_log) == before
