"""EditingFinished can fire on Return without any change to the rendered value."""
import pytest
from PyQt5.QtCore import Qt

from gui.components.widgets import LengthEntry
from gui.unit_state import UnitState
from machine.interface import ToolEntry
from machine.units import DisplayUnits
from tests.gui.test_main_window import step, win  # noqa: F401


@pytest.mark.parametrize("unit", [DisplayUnits.INCH, DisplayUnits.MM])
@pytest.mark.parametrize("initial", [-1.23456789, 0.0000001, 0.12345678])
def test_return_on_untouched_display_does_not_commit_rounding(qtbot, unit, initial):
    units = UnitState()
    units.set_units(unit)
    field = LengthEntry(units, initial)
    qtbot.addWidget(field)
    commits = []
    field.committed.connect(commits.append)
    qtbot.keyClick(field.edit, Qt.Key_Return)
    assert field.value_in() == initial
    assert not commits


def test_deliberate_retyping_display_precision_is_an_edit(qtbot):
    field = LengthEntry(UnitState(), 0.12345678)
    qtbot.addWidget(field)
    field.edit.selectAll()
    qtbot.keyClicks(field.edit, "0.1235")
    qtbot.keyClick(field.edit, Qt.Key_Return)
    assert field.value_in() == 0.1235


def test_comment_only_save_after_return_preserves_tool(win, clock, qtbot):
    original = ToolEntry(9, -1.23456789, 0.12345678, "first")
    assert win.backend.set_tool(original).ok
    step(win, clock, 0.05)
    tab = win.tools
    tab.spin_number.setValue(9)
    qtbot.keyClick(tab.entry_z.edit, Qt.Key_Return)
    win.ribbon.btn_mm.click()
    step(win, clock, 0.05)
    qtbot.keyClick(tab.entry_dia.edit, Qt.Key_Return)
    tab.edit_comment.setText("revised")
    assert tab.save_tool().ok
    step(win, clock, 0.05)
    saved = next(t for t in win.backend.snapshot.tools if t.number == 9)
    assert saved == ToolEntry(9, original.z_offset_in, original.diameter_in,
                             "[FLAT] revised")   # explicit type tag (Jacob 23:55Z)
