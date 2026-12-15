"""Offline manual setup, both optional measuring devices absent."""
from dataclasses import replace

import pytest

from machine.interface import CommandStatus, ToolEntry, table_edit_block_reason
from tests.conftest import ready


def test_manual_setup_without_devices(mock, clock):
    initial = ready(mock, clock)
    cfg = mock.probe_config()
    assert not cfg.work_probe and not cfg.tool_setter
    for kind in ("z_down", "tool"):
        assert mock.probe_cycle(kind).status is CommandStatus.REJECTED
    assert mock.poll().axes == initial.axes
    assert mock.select_wcs("G55").ok
    assert mock.set_tool(ToolEntry(2, 0.625, 0.125)).ok
    assert mock.change_tool(1).ok
    assert mock.confirm_tool_change(1).ok
    for axis in range(3):
        assert mock.touch_off(axis, 0.0).ok
    datum = mock.poll()
    assert datum.active_wcs == "G55"
    assert [a.work_in for a in datum.axes] == pytest.approx([0, 0, 0])
    assert mock.change_tool(2).ok
    assert mock.confirm_tool_change(1).status is CommandStatus.REJECTED
    assert mock.abort().ok
    assert mock.confirm_tool_change(2).status is CommandStatus.REJECTED
    cancelled = mock.poll()
    assert cancelled.tool_change_request is None and cancelled.tool == 1
    assert cancelled.offsets == datum.offsets
    assert mock.change_tool(2).ok
    assert mock.confirm_tool_change(2).ok
    final = mock.poll()
    assert final.tool == 2 and final.offsets.tool_length_in == 0.625
    assert final.offsets.wcs == datum.offsets.wcs
    assert final.axes[2].work_in == pytest.approx(0.375)
    assert [a.machine_in for a in final.axes] == [a.machine_in for a in datum.axes]


@pytest.mark.parametrize("action", ["delete", "edit"])
def test_table_frozen_during_manual_change(mock, clock, action):
    ready(mock, clock)
    assert mock.change_tool(1).ok
    before = mock.poll()
    assert before.tool_change_request == 1
    result = mock.delete_tool(1) if action == "delete" else mock.set_tool(ToolEntry(1, 0.5))
    assert result.status is CommandStatus.REJECTED
    assert mock.poll().tools == before.tools
    assert mock.confirm_tool_change(1).ok
    assert mock.poll().offsets.tool_length_in == 1.0


def test_table_frozen_during_probe(mock, clock):
    idle = ready(mock, clock)
    assert table_edit_block_reason(replace(idle, probe_busy=True))
    assert not table_edit_block_reason(idle)
