"""Operator feedback and session defaults. Offline widgets and mock only."""
import pytest

from gui.main_window import MainWindow
from machine.interface import CommandResult, CommandStatus
from machine.mock_backend import MockBackend
from machine.units import DisplayUnits
from tests.gui.test_main_window import step, win  # noqa: F401


@pytest.mark.parametrize("status,reason", [
    (CommandStatus.REJECTED, "tool table not saved: locked"),
    (CommandStatus.TIMED_OUT, "tool table saved, controller reload unconfirmed"),
    (CommandStatus.REJECTED, "tool table saved, controller reload unconfirmed (status 3)"),
])
def test_failed_save_message_and_pending_edit(win, clock, monkeypatch, status, reason):
    step(win, clock, 0.1)
    tab = win.tools
    win.tabs.setCurrentWidget(tab)
    before = win.backend.snapshot.tools
    calls = []

    def fail(entry):
        calls.append(entry)
        return CommandResult("test-42", "set_tool", status, reason)

    monkeypatch.setattr(win.backend, "set_tool", fail)
    tab.entry_z.edit.setText("-0.375")
    tab.entry_z.edit.setModified(True)
    tab.btn_save.click()
    step(win, clock, 0.2)
    assert len(calls) == 1 and calls[0].z_offset_in == -0.375
    for token in (reason, status.value, "test-42"):
        assert token in win.message_label.text()
        assert token in win.message_label.toolTip()
    assert win.backend.snapshot.tools == before
    assert tab.entry_z.value_in() == -0.375
    assert tab.table.item(0, 2).text() == "+1.0000"


def test_new_window_resets_units_without_replaying_edits(win, clock, qtbot):
    step(win, clock, 0.1)
    win.ribbon.btn_mm.click()
    win.tools.entry_z.edit.setText("-12.7")
    win.tools.entry_z.edit.setModified(True)
    win.manual.mdi_line.setText("G21 G1 X25.4 F254")
    assert win.units.units is DisplayUnits.MM
    win.close()
    backend = MockBackend(clock=clock)
    fresh = MainWindow(backend, start_timer=False)
    qtbot.addWidget(fresh)
    step(fresh, clock, 0.1)
    assert fresh.units.units is DisplayUnits.INCH
    assert fresh.ribbon.btn_in.isChecked()
    assert fresh.manual.mdi_line.text() == ""
    assert fresh.tools.table.item(0, 2).text() == "+1.0000"
    assert not backend.command_log
