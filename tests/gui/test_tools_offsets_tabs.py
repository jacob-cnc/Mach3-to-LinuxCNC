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
    assert tool.comment == "[FLAT] 1/8 in flat"      # explicit type tag + note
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
    banner = win.tool_change
    assert banner.isVisibleTo(win)
    assert "insert T1" in banner.lbl.text() and "sim end mill" in banner.lbl.text()
    assert banner.btn_confirm.isEnabled()
    assert banner.confirm().ok
    step(win, clock, 0.05)
    assert not banner.isVisibleTo(win)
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


def test_tool_change_banner_cancel_and_spindle_block(win, clock):
    make_ready(win, clock)
    b = win.backend
    assert b.change_tool(1).ok
    b._spindle_dir = 1
    step(win, clock, 0.05)
    banner = win.tool_change
    assert not banner.btn_confirm.isEnabled()
    assert "spindle" in banner.lbl_block.text()
    assert banner.cancel().ok
    step(win, clock, 0.05)
    assert not banner.isVisibleTo(win)
    assert b.snapshot.tool == 0


def test_window_still_fits_with_tool_change_banner(win, clock):
    from PyQt5.QtWidgets import QApplication
    make_ready(win, clock)
    assert win.backend.change_tool(1).ok
    step(win, clock, 0.05)
    win.resize(1920, 1080)
    win.show()
    for i in range(win.tabs.count()):
        win.tabs.setCurrentIndex(i)
        QApplication.processEvents()
    assert win.tool_change.isVisible()
    assert (win.width(), win.height()) == (1920, 1080)
    assert win.centralWidget().minimumSizeHint().height() <= 1080


def test_diagnostics_hal_view(win, clock):
    from machine.interface import HalPin
    d = win.diagnostics
    step(win, clock, 0.05)
    assert d.hal.rowCount() == 0 and "offline" in d.hal_note.text()
    d._update_hal((HalPin("estop-ok", "BIT", "IN", True, True),
                   HalPin("mpg-x", "S32", "IN", False, 0)))
    assert d.hal.item(0, 3).text() == "linked" and d.hal.item(0, 4).text() == "ON"
    assert d.hal.item(1, 3).text() == "NOT LINKED"
    assert "1 pin(s)" in d.hal_note.text()


@pytest.mark.parametrize("diameter, text", [
    (0.0625, "1.588"), (0.1875, "4.762"),
    (0.06249999, "1.587"), (0.06250001, "1.588"),
])
def test_fractional_tool_metric_rounding(win, clock, diameter, text):
    t = win.tools
    step(win, clock, 0.05)
    t.spin_number.setValue(5)
    t.entry_dia.set_value_in(diameter)
    t.entry_z.set_value_in(-diameter)
    assert t.save_tool().ok
    step(win, clock, 0.05)
    win.ribbon.btn_mm.click()
    step(win, clock, 0.05)
    assert t.table.item(1, 1).text() == t.entry_dia.edit.text() == text
    assert t.table.item(1, 2).text() == t.entry_z.edit.text() == "-" + text
    assert t.editor_entry().diameter_in == diameter
    assert t.editor_entry().z_offset_in == -diameter


def test_explicit_tool_fields_round_trip(win, clock):
    """Jacob 2026-12-16 23:55Z: tool definitions are explicit fields."""
    from machine.interface import ToolEntry
    from machine.tool_shape import parse_comment
    t = win.tools
    t.spin_number.setValue(5)
    t.entry_dia.set_value_in(0.375)
    t.entry_dia.committed.emit(0.375)
    t.combo_type.setCurrentIndex(t.combo_type.findData("bull"))
    assert not t.entry_corner.isHidden() and t.spin_angle.isHidden()
    t.entry_corner.set_value_in(0.25)                 # more than D/2: refused
    t.entry_corner.committed.emit(0.25)
    assert not t.btn_save.isEnabled() and "half the diameter" in t.chip_edit.text()
    t.entry_corner.set_value_in(0.03)
    t.entry_corner.committed.emit(0.03)
    t.spin_flutes.setValue(4)
    t.edit_comment.setText("3/8 carbide")
    assert t.btn_save.isEnabled()
    assert t.save_tool().ok
    step(win, clock, 0.05)
    tool = next(x for x in win.backend.snapshot.tools if x.number == 5)
    spec, note, tagged = parse_comment(tool.comment)
    assert tagged and spec.kind == "bull" and spec.corner_in == pytest.approx(0.03)
    assert spec.flutes == 4 and note == "3/8 carbide"
    row = next(r for r in range(t.table.rowCount()) if t.table.item(r, 0).text() == "T5")
    assert t.table.item(row, 3).text() == "Bull nose end mill"
    assert t.table.item(row, 4).text() == "3/8 carbide"
    # A drill: the angle field appears with its default
    t.combo_type.setCurrentIndex(t.combo_type.findData("drill"))
    assert not t.spin_angle.isHidden() and t.spin_angle.value() == 118.0
    # A legacy comment is guessed, flagged and kept verbatim until edited
    assert win.backend.set_tool(ToolEntry(8, 2.0, 0.125, "1/8 ball nose")).ok
    step(win, clock, 0.05)
    t.spin_number.setValue(8)
    assert t.combo_type.currentData() == "ball" and not t.lbl_guessed.isHidden()
    assert t.editor_entry().comment == "1/8 ball nose"
    # A garbled stored number is refused, never read as 0 (Codex, CAM 0.2)
    bad = "[BULL CR=0.03.0 N=4] 3/8 carbide"
    assert win.backend.set_tool(ToolEntry(9, 2.0, 0.375, bad)).ok
    step(win, clock, 0.05)
    t.spin_number.setValue(9)
    assert "unreadable" in t.lbl_guessed.text() and not t.lbl_guessed.isHidden()
    assert t.edit_comment.text() == bad
    row = next(r for r in range(t.table.rowCount()) if t.table.item(r, 0).text() == "T9")
    assert t.table.item(row, 3).text() == "Bull nose end mill (bad fields)"


def test_thread_and_chamfer_mill_fields(win, clock):
    """CAM tag format (Conversational Mill thread, 2026-12-17): THREAD and CHAMFER."""
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import LIVE_SCREEN_SIZE
    from machine.tool_shape import parse_comment
    t = win.tools
    t.spin_number.setValue(11)
    t.entry_dia.set_value_in(0.25)
    t.entry_dia.committed.emit(0.25)
    t.combo_type.setCurrentIndex(t.combo_type.findData("thread"))
    assert t.spin_rows.value() == 1 and t.spin_angle.value() == 60.0
    assert not t.entry_pmin.isHidden() and t.entry_pitch.isHidden()
    assert not t.btn_save.isEnabled() and "tooth length" in t.chip_edit.text()
    t.spin_rows.setValue(4)                             # multi form: pitch, no range
    assert not t.entry_pitch.isHidden() and t.entry_pmin.isHidden()
    for e, v in ((t.entry_tooth, 0.2), (t.entry_ofs, 0.02), (t.entry_reach, 0.6)):
        e.set_value_in(v)
        e.committed.emit(v)
    assert not t.btn_save.isEnabled() and "pitch" in t.chip_edit.text()
    t.entry_pitch.set_value_in(0.05)
    t.entry_pitch.committed.emit(0.05)
    assert t.btn_save.isEnabled()
    # the longest form still fits the lathe screen
    w, h = LIVE_SCREEN_SIZE
    win.resize(w, h)
    win.show()
    win.tabs.setCurrentWidget(t)
    QApplication.processEvents()
    assert (win.width(), win.height()) == (w, h)
    assert t.save_tool().ok
    step(win, clock, 0.05)
    tool = next(x for x in win.backend.snapshot.tools if x.number == 11)
    assert tool.comment == "[THREAD A=60 ROWS=4 P=0.0500 TL=0.2000 OFS=0.0200 RCH=0.6000 V=1]"
    t.spin_number.setValue(1)
    t.spin_number.setValue(11)                          # reload from the table
    assert t.spin_rows.value() == 4 and t.entry_pitch.value_in() == pytest.approx(0.05)
    t.combo_type.setCurrentIndex(t.combo_type.findData("chamfer"))
    assert t.spin_angle.value() == 60.0 and not t.entry_tip.isHidden()
    assert t.spin_rows.isHidden() and t.entry_tooth.isHidden()
    t.spin_angle.setValue(90.0)
    t.entry_tip.set_value_in(0.05)
    t.entry_tip.committed.emit(0.05)
    spec, _n, tagged = parse_comment(t.editor_entry().comment)
    assert tagged and spec.kind == "chamfer" and spec.tip_in == pytest.approx(0.05)
    assert spec.rows == 0 and spec.tooth_in == 0 and spec.reach_in == pytest.approx(0.6)
