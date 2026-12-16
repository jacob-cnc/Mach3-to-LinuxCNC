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


def test_export_after_disconnect(win, tmp_path, monkeypatch):
    import json
    from pathlib import Path
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    tab = win.diagnostics
    win.tabs.setCurrentWidget(tab)
    win.resize(1920, 1080)
    win.show()
    tab.add_controller_message("<fault>\nµm")
    tab._missing_rows = 2
    win.backend.disconnect()
    tab.update_snapshot(win.backend.poll())
    before = list(win.backend.command_log)
    tab.save_log.click()
    tab.save_log.click()
    assert "Saved" in tab.export_note.text()
    assert win.minimumSizeHint().height() <= 1080
    assert win.minimumSizeHint().width() <= 1920
    files = list((tmp_path / "Industry Mill Logs").glob("*.json"))
    assert len(files) == 2
    for path in files:
        report = json.loads(path.read_text(encoding="utf8"))
        assert report["mode_at_export"] == "offline"
        assert report["missing_rows"] == 2
        assert report["rows"][-1]["detail"] == "<fault>\nµm"
    assert list(win.backend.command_log) == before


def test_export_failure_keeps_log(win, tmp_path, monkeypatch):
    from pathlib import Path
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    (tmp_path / "Industry Mill Logs").write_text("existing")
    tab = win.diagnostics
    tab.add_controller_message("retained")
    tab.save_log.click()
    assert "failed" in tab.export_note.text()
    assert tab.log.item(tab.log.rowCount() - 1, 4).text() == "retained"
