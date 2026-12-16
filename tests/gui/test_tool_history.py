"""Tool identity, draft and length readouts across controller gaps."""
from dataclasses import replace

import pytest

from gui.tools.tools_tab import ToolsTab
from gui.unit_state import UnitState
from machine.interface import Freshness, ToolEntry
from tests.conftest import ready


@pytest.fixture
def tab(qtbot, mock, clock):
    ready(mock, clock)
    t = ToolsTab(mock, UnitState())
    qtbot.addWidget(t)
    return t


@pytest.mark.parametrize("gap", ["missing", "stale", "disconnect"])
def test_draft_through_outage(tab, mock, gap):
    good = mock.snapshot
    bad = replace(good, connected=gap != "disconnect", tool=1,
                  freshness=Freshness.STALE if gap == "stale" else Freshness.MISSING)
    tab.update_snapshot(good)
    tab.edit_comment.setText("keep draft")
    before = list(mock.command_log)
    tab.update_snapshot(bad)
    tab.units.toggle()
    assert tab.lbl_spindle_tool.text() == tab.lbl_tlo.text() == "--"
    assert "unavailable" in tab.chip_tlo.text()
    assert tab.table.rowCount() == 0
    for button in (tab.btn_change, tab.btn_save, tab.btn_reload, tab.btn_delete):
        assert not button.isEnabled()
    for action in (tab.change_tool, tab.save_tool, tab.delete_tool):
        assert action() is None
    tab.update_snapshot(good)
    assert tab.table.rowCount() == len(good.tools)
    assert tab.edit_comment.text() == "keep draft"
    assert tab.btn_save.isEnabled()
    assert mock.command_log == before
    tab.update_snapshot(bad)
    tab.update_snapshot(replace(good, tools=(ToolEntry(1, 0.75),)))
    assert "changed" in tab.chip_edit.text()
    assert not tab.btn_save.isEnabled()
    assert tab.edit_comment.text() == "keep draft"


def test_first_sample_and_units(tab, mock):
    s = mock.snapshot
    tab.update_snapshot(replace(s, connected=False, tools=()))
    fresh = replace(s, tool=1, offsets=replace(s.offsets, tool_length_in=1))
    tab.update_snapshot(fresh)
    assert tab.editor_entry() == s.tools[0]
    assert "matches" in tab.chip_tlo.text()
    tab.units.toggle()
    assert tab.lbl_tlo.text() == tab.units.length(1)


@pytest.mark.parametrize("rows,active", [
    ((), 1.0), ((ToolEntry(1, float("nan")),), 1.0),
    ((ToolEntry(1, 1.0),), float("nan")),
    ((ToolEntry(1, 1.0), ToolEntry(1, 2.0)), 1.0),
])
def test_unverifiable_compensation(tab, mock, rows, active):
    s = mock.snapshot
    tab.update_snapshot(replace(s, tool=1, tools=rows,
                                offsets=replace(s.offsets, tool_length_in=active)))
    assert "matches" not in tab.chip_tlo.text()
    assert "unavailable" in tab.chip_tlo.text()


def test_duplicate_before_paint(tab, mock):
    tab.update_snapshot(mock.snapshot)
    before = list(mock.command_log)
    mock._snap = replace(mock.snapshot, tools=mock.snapshot.tools * 2)
    assert tab.save_tool() is None
    assert tab.change_tool() is None
    assert tab.delete_tool() is None
    assert mock.command_log == before


def test_gap_after_save_requires_readback(tab, mock):
    tab.update_snapshot(mock.snapshot)
    tab.edit_comment.setText("new draft")
    assert tab.save_tool().ok
    tab.update_snapshot(replace(mock.snapshot, connected=False))
    assert tab._awaiting_refresh
    tab.update_snapshot(mock.poll())
    assert not tab._awaiting_refresh
    assert tab.btn_save.isEnabled()
    assert tab.edit_comment.text() == "new draft"


def test_tool_conflict_survives_value_return(tab, mock):
    original = mock.snapshot.tools[0]
    tab.update_snapshot(mock.snapshot)
    tab.spin_number.setValue(original.number)
    tab.edit_comment.setText("draft")
    for entry in (replace(original, comment="replacement"), original):
        assert mock.set_tool(entry).ok
        tab.update_snapshot(mock.poll())
    tab.units.toggle()
    assert tab.edit_comment.text() == "draft"
    assert not tab.btn_save.isEnabled()
    before = list(mock.command_log)
    for action in (tab.save_tool, tab.delete_tool, tab.change_tool):
        assert action() is None
    assert mock.command_log == before
    tab.btn_reload.click()
    assert tab.editor_entry() == original
    assert tab.btn_save.isEnabled()


@pytest.mark.parametrize("action", ["save", "delete", "add"])
def test_delayed_tool_readback(tab, mock, action):
    before = mock.snapshot
    tab.update_snapshot(before)
    if action == "add":
        tab.spin_number.setValue(44)
    tab.edit_comment.setText("readback")
    assert (tab.delete_tool if action == "delete" else tab.save_tool)().ok
    after = mock.poll()
    for _ in range(2):
        tab.update_snapshot(before)
        assert not tab.btn_save.isEnabled()
        assert tab.save_tool() is None
    tab.update_snapshot(after)
    assert tab.btn_save.isEnabled()
    assert tab.edit_comment.text() == ("" if action == "delete" else "readback")


def test_unexpected_tool_during_readback_needs_reload(tab, mock):
    tab.update_snapshot(mock.snapshot)
    tab.edit_comment.setText("my edit")
    assert tab.save_tool().ok
    saved = mock.poll()
    assert mock.set_tool(replace(saved.tools[0], comment="other")).ok
    tab.update_snapshot(mock.poll())
    tab.update_snapshot(saved)
    assert not tab.btn_save.isEnabled()
    assert tab.save_tool() is None
