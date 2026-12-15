"""Exercise the real guided resume dialog with a mock backend."""
import pytest
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication, QDialogButtonBox, QLabel, QPlainTextEdit

from tests.gui.test_run_resume import ready_with_program, prog, win  # noqa: F401


@pytest.mark.parametrize("choice", ["Return", "Enter", "Escape", "Cancel", "Arm resume"])
def test_resume_confirmation(qtbot, win, clock, prog, choice):
    ready_with_program(win, clock, prog)
    run = win.run
    run.spin_line.setValue(11)
    old = win.gate.loaded
    before = list(win.backend.command_log)
    observed = {}

    def respond():
        dialog = QApplication.activeModalWidget()
        try:
            box = dialog.findChild(QDialogButtonBox)
            buttons = {b.text().replace("&", ""): b for b in box.buttons()}
            observed["defaults"] = [text for text, b in buttons.items() if b.isDefault()]
            pre = dialog.findChild(QPlainTextEdit)
            observed["preview"] = pre.toPlainText()
            observed["readonly"] = pre.isReadOnly()
            observed["labels"] = [lab.text() for lab in dialog.findChildren(QLabel)]
            if choice in buttons:
                qtbot.mouseClick(buttons[choice], Qt.LeftButton)
            else:
                qtbot.keyClick(dialog.focusWidget() or dialog, getattr(Qt, "Key_" + choice))
            observed["closed"] = not dialog.isVisible()
        finally:
            if dialog and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(0, respond)
    plan = run.request_resume()
    assert observed["readonly"] and observed["closed"]
    if choice == "Arm resume":
        assert plan is not None
        assert observed["preview"] == "\n".join(plan.preamble)
        assert all("•  " + line in observed["labels"] for line in plan.summary)
        assert win.gate.loaded is not old
        assert [r.command for _, r, _ in win.backend.command_log[len(before):]] == ["load_program"]
    else:
        assert plan is None
        assert win.gate.loaded is old
        assert win.backend.command_log == before
    assert observed["defaults"] == ["Cancel"]
