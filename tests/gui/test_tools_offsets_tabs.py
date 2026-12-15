"""Tools and Offsets tabs (pytest-qt, offscreen, mock backend)."""

import pytest

from machine.interface import CommandStatus
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401


def test_tools_tab_lists_controller_table_with_units(win, clock):
    step(win, clock, 0.05)
    t = win.tools
    assert t.table.rowCount() == 1
    assert t.table.item(0, 0).text() == "T1"
    assert t.table.item(0, 1).text() == "0.2500"
    assert t.table.item(0, 2).text() == "+1.0000"
    assert "(in)" in t.table.horizontalHeaderItem(1).text()
    win.ribbon.btn_mm.click()
    step(win, clock, 0.05)
    assert t.table.item(0, 2).text() == "+25.400"
    assert "(mm)" in t.table.horizontalHeaderItem(1).text()


def test_add_tool_typed_in_mm_is_stored_in_inches(win, clock):
    t = win.tools
    win.ribbon.btn_mm.click()
    step(win, clock, 0.05)
    t.spin_number.setValue(4)
    assert "new" in t.chip_edit.text()
    t.entry_dia.edit.setText("3.175")
    t.entry_dia.edit.setModified(True)                 # typed, Enter not pressed
    t.entry_z.edit.setText("38.1")
    t.entry_z.edit.setModified(True)
    t.edit_comment.setText("1/8 in flat")
    assert t.save_tool().ok
    step(win, clock, 0.05)
    tool = [x for x in win.backend.snapshot.tools if x.number == 4][0]
    assert tool.diameter_in == pytest.approx(0.125)
    assert tool.z_offset_in == pytest.approx(1.5)
    assert tool.comment == "1/8 in flat"
    assert t.table.rowCount() == 2
    assert "Editing T4" in t.chip_edit.text()


def test_select_row_loads_editor_and_delete(win, clock):
    t = win.tools
    assert win.backend.set_tool(__import__("machine.interface", fromlist=["ToolEntry"])
                                .ToolEntry(7, 2.0, 0.0625, "drill")).ok
    step(win, clock, 0.05)
    t.table.selectRow(1)
    assert t.spin_number.value() == 7
    assert t.entry_z.value_in() == 2.0 and t.edit_comment.text() == "drill"
    assert t.delete_tool().ok
    step(win, clock, 0.05)
    assert t.table.rowCount() == 1


def test_change_tool_shows_spindle_and_length(win, clock):
    make_ready(win, clock)
    t = win.tools
    t.spin_number.setValue(1)
    assert t.change_tool().ok
    step(win, clock, 0.05)
    assert t.lbl_spindle_tool.text() == "T1"
    assert t.lbl_tlo.text() == "+1.0000"
    assert "matches" in t.chip_tlo.text()
    assert not t.btn_delete.isEnabled()                 # in the spindle
    # Edit the spindle tool's length: warn until the next change / G43.
    t.entry_z.set_value_in(1.25)
    assert t.save_tool().ok
    step(win, clock, 0.05)
    assert "differs" in t.chip_tlo.text()


def test_offsets_tab_rows_and_set(win, clock):
    make_ready(win, clock)
    o = win.offsets
    step(win, clock, 0.05)
    assert o.table.rowCount() == 10
    assert o.table.item(0, 0).text() == "G54" and o.table.item(0, 4).text() == "active"
    assert o.table.item(9, 0).text() == "G92"
    o.table.selectRow(1)
    assert o.selected_name == "G55"
    o.entries[0].edit.setText("1.5")
    o.entries[0].edit.setModified(True)
    assert o.set_axis(0).ok
    step(win, clock, 0.05)
    assert win.backend.snapshot.offsets.wcs[1][0] == 1.5
    assert o.table.item(1, 1).text() == "+1.5000"
    assert o.activate().ok
    step(win, clock, 0.05)
    assert o.lbl_active.text() == "G55"
    assert o.table.item(1, 4).text() == "active"
    assert win.backend.snapshot.active_wcs == "G55"


def test_offsets_set_refused_when_not_homed(win, clock):
    o = win.offsets
    step(win, clock, 0.05)
    r = o.set_all()
    assert r.status is CommandStatus.REJECTED


def test_offsets_shown_in_mm(win, clock):
    make_ready(win, clock)
    assert win.backend.set_work_offset("G54", {2: -1.0}).ok
    win.ribbon.btn_mm.click()
    step(win, clock, 0.05)
    assert win.offsets.table.item(0, 3).text() == "-25.400"
