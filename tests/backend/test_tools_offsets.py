"""Tool table and work offsets on the mock (same API as LiveBackend)."""

import pytest

from machine.cycle import ProgramState
from machine.interface import CommandStatus, ToolEntry, WCS_NAMES, tool_entry_problem
from tests.conftest import ready, run


def test_default_table_matches_sim_placeholder(mock):
    s = mock.poll()
    assert [t.number for t in s.tools] == [1]
    assert s.tools[0].diameter_in == 0.25 and s.tools[0].z_offset_in == 1.0
    assert s.offsets.active_index == 0 and s.active_wcs == "G54"


@pytest.mark.parametrize("entry, why", [
    (ToolEntry(0), "tool number"),
    (ToolEntry(100000), "tool number"),
    (ToolEntry(2, 11.0), "length offset"),
    (ToolEntry(2, 0.0, -0.1), "diameter"),
    (ToolEntry(2, 0.0, 3.0), "diameter"),
    (ToolEntry(2, comment="a;b"), "comment"),
    (ToolEntry(2, float("nan")), "length offset"),
])
def test_tool_entry_validation(entry, why):
    assert why in tool_entry_problem(entry)


def test_add_edit_delete_tool(mock):
    assert mock.set_tool(ToolEntry(3, 1.75, 0.125, "1/8 flat")).ok
    assert mock.set_tool(ToolEntry(3, 1.8, 0.125, "1/8 flat")).ok
    s = mock.poll()
    assert [t.number for t in s.tools] == [1, 3]
    assert s.tools[1].z_offset_in == 1.8
    assert mock.delete_tool(3).ok
    assert mock.delete_tool(3).status is CommandStatus.REJECTED
    bad = mock.set_tool(ToolEntry(0))
    assert bad.status is CommandStatus.REJECTED


def test_tool_change_applies_length_and_spindle_tool_cannot_be_deleted(mock, clock):
    ready(mock, clock)
    z0 = mock.poll().axes[2].work_in
    assert mock.change_tool(1).ok
    assert mock.poll().tool_change_request == 1
    assert mock.poll().tool == 0                       # not until the operator confirms
    assert mock.confirm_tool_change(1).ok
    s = mock.poll()
    assert s.tool_change_request is None
    assert s.tool == 1 and s.offsets.tool_length_in == 1.0
    assert s.axes[2].work_in == pytest.approx(z0 - 1.0)
    r = mock.delete_tool(1)
    assert r.status is CommandStatus.REJECTED and "spindle" in r.reason
    assert mock.change_tool(42).status is CommandStatus.REJECTED


def test_table_edits_refused_while_program_active(mock, clock, tmp_path):
    ready(mock, clock)
    assert mock.mdi("G0 X2 Y2 Z-1").ok
    run(mock, clock, 8.0)
    for a in range(3):
        assert mock.touch_off(a, 0.0).ok
    p = tmp_path / "p.ngc"
    p.write_text("G20\nG1 X1 F5\nG1 Y1\nM2\n")
    assert mock.load_program(str(p)).ok
    mock.panel_buttons(start=True)
    run(mock, clock, 0.1)
    mock.panel_buttons(start=False)
    run(mock, clock, 0.1)
    s = mock.poll()
    assert mock.run_program(s.pending_start_request).ok
    run(mock, clock, 0.2)
    assert mock.poll().program_state is ProgramState.RUNNING
    r = mock.set_tool(ToolEntry(9, 1.0))
    assert r.status is CommandStatus.REJECTED and r.reason == "program active"
    assert mock.set_work_offset("G55", {0: 1.0}).status is CommandStatus.REJECTED


def test_offsets_select_and_set(mock, clock):
    ready(mock, clock)
    x = mock.poll().axes[0].machine_in
    assert mock.set_work_offset("G55", {0: 1.5, 1: -0.5}).ok
    s = mock.poll()
    assert s.offsets.wcs[1] == (1.5, -0.5, 0.0)
    assert s.axes[0].work_in == pytest.approx(x)          # G54 still active
    assert mock.select_wcs("G55").ok
    s = mock.poll()
    assert s.active_wcs == "G55" and s.offsets.active_index == 1
    assert s.axes[0].work_in == pytest.approx(x - 1.5)
    assert mock.select_wcs("G60").status is CommandStatus.REJECTED
    assert mock.set_work_offset("G55", {}).status is CommandStatus.REJECTED


def test_touch_off_writes_the_active_system_only(mock, clock):
    ready(mock, clock)
    assert mock.select_wcs("G56").ok
    assert mock.touch_off(0, 0.0).ok
    s = mock.poll()
    assert s.axes[0].work_in == pytest.approx(0.0)
    assert s.offsets.wcs[2][0] == pytest.approx(s.axes[0].machine_in)
    assert s.offsets.wcs[0] == (0.0, 0.0, 0.0)


def test_touch_off_with_tool_length_keeps_reading(mock, clock):
    ready(mock, clock)
    assert mock.change_tool(1).ok and mock.confirm_tool_change(1).ok
    assert mock.touch_off(2, 0.25).ok
    assert mock.poll().axes[2].work_in == pytest.approx(0.25)


def test_clear_g92(mock, clock):
    ready(mock, clock)
    assert mock.clear_g92().ok
    assert mock.poll().offsets.g92 == (0.0, 0.0, 0.0)
    assert len(WCS_NAMES) == 9


def test_tool_change_waits_blocks_motion_and_can_be_cancelled(mock, clock):
    ready(mock, clock)
    assert mock.spindle(1, 12000).ok
    assert mock.change_tool(1).ok
    s = mock.poll()
    assert s.spindle_dir == 0                          # M6 stopped the spindle
    r = mock.mdi("G0 X1")
    assert r.status is CommandStatus.REJECTED and "tool change" in r.reason
    assert mock.change_tool(1).status is CommandStatus.REJECTED   # one at a time
    assert mock.abort().ok
    s = mock.poll()
    assert s.tool_change_request is None and s.tool == 0
    assert mock.confirm_tool_change(1).status is CommandStatus.REJECTED


def test_confirm_refused_while_spindle_commanded(mock, clock):
    ready(mock, clock)
    assert mock.change_tool(1).ok
    mock._spindle_dir = 1                              # e.g. restarted by hand
    run(mock, clock, 0.05)
    r = mock.confirm_tool_change(1)
    assert r.status is CommandStatus.REJECTED and "spindle" in r.reason
