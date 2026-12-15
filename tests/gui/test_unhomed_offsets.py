"""A partial home blocks coordinate edits without losing the operator draft."""
from dataclasses import replace

from gui.manual.manual_tab import ManualTab
from gui.offsets.offsets_tab import OffsetsTab
from gui.unit_state import UnitState
from tests.conftest import ready, run


def test_offset_controls_require_referencing(qtbot, mock, clock):
    units = UnitState()
    manual = ManualTab(mock, units)
    offsets = OffsetsTab(mock, units)
    qtbot.addWidget(manual)
    qtbot.addWidget(offsets)
    buttons = [*offsets.set_buttons, offsets.btn_set_all, offsets.btn_activate,
               offsets.btn_clear_g92, *manual.touch_buttons]
    initial = ready(mock, clock, home=False)
    count = len(mock.command_log)
    manual.update_snapshot(initial)
    offsets.update_snapshot(initial)
    assert manual.btn_home.isEnabled()
    draft = offsets.entries[0].edit
    draft.setText("1.25")
    draft.setModified(True)
    for button in buttons:
        assert not button.isEnabled() and "not homed" in button.toolTip()
        button.click()
    assert len(mock.command_log) == count
    manual.btn_home.click()
    done = run(mock, clock, 1.2)
    assert done.all_homed
    for tab in (manual, offsets):
        tab.update_snapshot(done)
    assert all(b.isEnabled() and not b.toolTip() for b in buttons)
    assert draft.text() == "1.25"
    assert mock.poll().offsets == initial.offsets
    partial = replace(done, axes=(*done.axes[:2], replace(done.axes[2], homed=False)))
    for tab in (manual, offsets):
        tab.update_snapshot(partial)
    assert all(not b.isEnabled() for b in buttons)
    assert len(mock.command_log) == count + 1
