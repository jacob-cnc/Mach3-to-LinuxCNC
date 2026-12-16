"""Read long controller faults without interpreting their contents as markup."""
from PyQt5.QtCore import Qt

from machine.interface import CommandResult, CommandStatus
from tests.gui.test_main_window import win  # noqa: F401


def test_literal_fault_survives_later_messages(win, qtbot):
    tab = win.diagnostics
    win.tabs.setCurrentWidget(tab)
    win.resize(1920, 1080)
    win.show()
    fault = "<b>G54 & G55</b>\n" + "line 27 " * 70 + "missing <tool>"
    before = list(win.backend.command_log)
    win.show_message(fault, "error")
    assert win.message_label.textFormat() == Qt.PlainText
    assert win.message_label.text() == fault
    assert "&lt;tool&gt;" in win.message_label.toolTip()
    tab.add_controller_message(fault)
    row = tab.log.rowCount() - 1
    item = tab.log.item(row, 4)
    qtbot.mouseClick(tab.log.viewport(), Qt.LeftButton, pos=tab.log.visualItemRect(item).center())
    assert tab.log_detail.isVisible() and tab.log_detail.isReadOnly()
    selected = tab.log_detail.toPlainText()
    assert selected.endswith("\n" + fault)
    assert "controller" in selected
    tab.add_controller_message("later")
    win.show_message("later")
    assert tab.log_detail.toPlainText() == selected
    tab.log.setCurrentCell(row + 1, 0)
    assert tab.log_detail.toPlainText().endswith("\nlater")
    assert win.minimumSizeHint().height() <= 1080
    assert list(win.backend.command_log) == before


def test_command_detail_includes_request_args_and_reason(win):
    tab = win.diagnostics
    reason = "Source changed. Reload before continuing."
    response = CommandResult("test-17", "load_program", CommandStatus.REJECTED, reason)
    path = "job " * 60 + "A&B.ngc"
    tab.add_command(response, path)
    tab.log.setCurrentCell(tab.log.rowCount() - 1, 1)
    detail = tab.log_detail.toPlainText()
    for token in (response.request_id, response.command, response.status.value, path, reason):
        assert token in detail
