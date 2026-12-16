"""Do not carry tool confirmation across a prompt change."""
from dataclasses import replace

import pytest
from PyQt5.QtCore import Qt

from gui.components.tool_change_banner import ToolChangeBanner
from gui.unit_state import UnitState
from machine.interface import Freshness, ToolEntry
from tests.conftest import ready


@pytest.fixture
def banner(qtbot, mock, clock):
    ready(mock, clock)
    assert mock.set_tool(ToolEntry(2, 0.75)).ok
    assert mock.change_tool(1).ok
    widget = ToolChangeBanner(mock, UnitState())
    qtbot.addWidget(widget)
    return widget


def test_no_prompt_is_not_a_wildcard(banner, mock):
    assert not banner.confirm().ok
    assert not mock.confirm_tool_change(None).ok
    assert mock.poll().tool_change_request == 1


@pytest.mark.parametrize("gap", ["stale", "disconnect"])
def test_no_insert_instruction_without_data(banner, mock, gap):
    fresh = mock.poll()
    banner.update_snapshot(fresh)
    banner.update_snapshot(replace(fresh, connected=gap != "disconnect",
                                   freshness=Freshness.STALE))
    assert not banner.btn_confirm.isEnabled()
    assert "insert" not in banner.lbl.text()
    assert not banner.confirm().ok
    assert mock.poll().tool_change_request == 1


@pytest.mark.parametrize("change", ["different", "withdrawn", "stale", "spindle", "entry"])
def test_held_confirm_does_not_transfer(banner, mock, qtbot, change):
    fresh = mock.poll()
    banner.update_snapshot(fresh)
    button = banner.btn_confirm
    qtbot.mousePress(button, Qt.LeftButton)
    assert button.isDown()
    if change == "different":
        mock._tc_request = 2
    elif change == "entry":
        mock._tools[1] = ToolEntry(1, 0.25)
    elif change == "withdrawn":
        banner.update_snapshot(replace(fresh, tool_change_request=None))
    elif change == "stale":
        banner.update_snapshot(replace(fresh, freshness=Freshness.STALE))
    else:
        banner.update_snapshot(replace(fresh, spindle_dir=1))
    banner.update_snapshot(mock.poll())
    before = list(mock.command_log)
    qtbot.mouseRelease(button, Qt.LeftButton)
    assert mock.command_log == before
    expected = 2 if change == "different" else 1
    assert mock.poll().tool_change_request == expected
    qtbot.mouseClick(button, Qt.LeftButton)
    assert mock.poll().tool == expected
    assert len(mock.command_log) == len(before) + 1


def test_keyboard_release_does_not_confirm_replacement(banner, mock, qtbot):
    banner.update_snapshot(mock.poll())
    button = banner.btn_confirm
    qtbot.keyPress(button, Qt.Key_Space)
    assert button.isDown()
    mock._tc_request = 2
    banner.update_snapshot(mock.poll())
    qtbot.keyRelease(button, Qt.Key_Space)
    assert mock.poll().tool_change_request == 2
    qtbot.keyClick(button, Qt.Key_Space)
    assert mock.poll().tool == 2


def test_same_request_through_repaint(banner, mock, qtbot):
    banner.update_snapshot(mock.poll())
    button = banner.btn_confirm
    qtbot.mousePress(button, Qt.LeftButton)
    banner.update_snapshot(mock.poll())
    qtbot.mouseRelease(button, Qt.LeftButton)
    assert mock.poll().tool == 1


def test_new_table_value_before_banner_refresh_needs_new_confirmation(banner, mock):
    banner.update_snapshot(mock.poll())
    mock._tools[1] = ToolEntry(1, 0.625, 0.125, "revised")
    mock.poll()  # controller snapshot advanced before the prompt was refreshed
    assert not banner.confirm().ok
    assert mock.poll().tool_change_request == 1
    banner.update_snapshot(mock.snapshot)
    assert "revised" in banner.lbl.text()
    assert banner.confirm().ok
    assert mock.poll().tool == 1


def test_duplicate_prompt_entry_is_ambiguous(banner, mock):
    snap = mock.poll()
    banner.update_snapshot(replace(snap, tools=(*snap.tools, ToolEntry(1, 0.25))))
    assert not banner.btn_confirm.isEnabled()
    assert "Duplicate" in banner.lbl_block.text()
    assert not banner.confirm().ok
    assert mock.poll().tool_change_request == 1
