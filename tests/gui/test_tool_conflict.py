"""Offline Tools editor conflict tests."""
import pytest

from machine.interface import ToolEntry
from tests.gui.test_main_window import step, win  # noqa: F401


@pytest.mark.parametrize("operation", ["save_tool", "delete_tool", "change_tool"])
@pytest.mark.parametrize("change", ["dimension", "comment", "removed", "added"])
def test_conflict_requires_deliberate_reload(win, clock, change, operation):
    step(win, clock, 0.05)
    tab = win.tools
    number = 4 if change == "added" else 1
    tab.spin_number.setValue(number)
    tab.edit_comment.setText("pending draft")
    if change == "removed":
        assert win.backend.delete_tool(number).ok
    else:
        original = win.backend.snapshot.tools[0]
        other = ToolEntry(number, 1.25 if change == "dimension" else original.z_offset_in,
                          original.diameter_in, original.comment if change == "dimension" else "external")
        assert win.backend.set_tool(other).ok
    step(win, clock, 0.05)
    assert tab.edit_comment.text() == "pending draft"
    assert "changed" in tab.chip_edit.text()
    assert not any(b.isEnabled() for b in (tab.btn_save, tab.btn_delete, tab.btn_change))
    before = list(win.backend.command_log)
    assert getattr(tab, operation)() is None
    win.ribbon.btn_mm.click()
    step(win, clock, 0.05)
    assert list(win.backend.command_log) == before
    assert not tab.btn_save.isEnabled()
    assert tab.btn_reload.isEnabled()
    tab.btn_reload.click()
    assert list(win.backend.command_log) == before
    assert tab.editor_entry() == (ToolEntry(number) if change == "removed" else other)
    assert tab.btn_save.isEnabled()
    assert tab.btn_delete.isEnabled() == (change != "removed")


def test_unrelated_refresh_keeps_draft_and_own_save_roundtrips(win, clock):
    step(win, clock, 0.05)
    tab = win.tools
    tab.edit_comment.setText("draft")
    assert win.backend.set_tool(ToolEntry(7, 2, .25)).ok
    step(win, clock, 0.05)
    assert tab.edit_comment.text() == "draft"
    assert tab.save_tool().ok
    step(win, clock, 0.05)
    assert tab.btn_save.isEnabled()
    assert tab.edit_comment.text() == "draft"
    assert tab.delete_tool().ok
    step(win, clock, 0.05)
    assert tab.btn_save.isEnabled()
    assert not tab.btn_delete.isEnabled()
    assert "new" in tab.chip_edit.text()


def test_wait_for_refresh_after_accepted_save(win, clock):
    step(win, clock, 0.05)
    tab = win.tools
    tab.edit_comment.setText("saved once")
    assert tab.save_tool().ok
    before = list(win.backend.command_log)
    assert "Waiting" in tab.chip_edit.text()
    assert tab.btn_reload.isHidden()
    assert tab.save_tool() is None
    assert tab.delete_tool() is None
    assert list(win.backend.command_log) == before
    step(win, clock, 0.05)
    assert tab.btn_save.isEnabled()
    assert tab.editor_entry() == win.backend.snapshot.tools[0]


def test_reloading_long_existing_comment_preserves_it(win, clock):
    step(win, clock, 0.05)
    tab = win.tools
    comment = "reference " * 9 + "end"
    assert win.backend.set_tool(ToolEntry(1, 1, .25, comment)).ok
    step(win, clock, 0.05)
    tab.btn_reload.click()
    assert tab.editor_entry().comment == comment
    tab.entry_z.set_value_in(1.25)
    assert tab.save_tool().ok
    step(win, clock, 0.05)
    assert win.backend.snapshot.tools[0].comment == comment


def test_backend_already_refreshed_before_display(win, clock):
    step(win, clock, 0.05)
    tab = win.tools
    tab.edit_comment.setText("old draft")
    assert win.backend.set_tool(ToolEntry(1, 2, .125, "external")).ok
    win.backend.poll()
    before = list(win.backend.command_log)
    assert tab.save_tool() is None
    assert list(win.backend.command_log) == before
    step(win, clock, 0.05)
    assert tab.edit_comment.text() == "old draft"
    assert not tab.btn_save.isEnabled()


@pytest.mark.parametrize("action", ["new", "deleted"])
def test_unused_number_does_not_inherit_tool_geometry(win, clock, action):
    tool = ToolEntry(7, 2.125, 0.25, "drill")
    assert win.backend.set_tool(tool).ok
    step(win, clock, 0.05)
    tab = win.tools
    tab.spin_number.setValue(7)
    assert tab.editor_entry() == tool
    if action == "new":
        tab.spin_number.setValue(8)
        number = 8
    else:
        assert tab.delete_tool().ok
        step(win, clock, 0.05)
        number = 7
    assert "new" in tab.chip_edit.text()
    assert tab.editor_entry() == ToolEntry(number)
    assert not any(t.number == number for t in win.backend.snapshot.tools)
