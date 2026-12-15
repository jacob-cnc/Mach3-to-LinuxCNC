"""The panel cannot dispatch a job while its replacement is under review."""
import pytest
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication

from machine.cycle import ProgramState
from tests.gui.test_run_resume import (press_start, prog, ready_with_program,
                                       step, win)  # noqa: F401


@pytest.mark.parametrize("accept", [False, True])
def test_panel_start_during_review_requires_fresh_press(win, clock, prog, accept):
    ready_with_program(win, clock, prog)
    b = win.backend
    win.run.spin_line.setValue(11)
    prior = len(b.command_log)
    during = []

    def panel():
        dialog = QApplication.activeModalWidget()
        try:
            b.panel_buttons(start=True)
            step(win, clock, .15)
            during.append(b.snapshot.program_state)
        finally:
            dialog.accept() if accept else dialog.reject()

    QTimer.singleShot(0, panel)
    plan = win.run.request_resume()
    assert during == [ProgramState.IDLE]
    assert (plan is not None) == accept
    step(win, clock, .2)
    b.panel_buttons(start=False)
    step(win, clock, .2)
    assert b.snapshot.program_state is ProgramState.IDLE
    assert [res.command for _, res, _ in b.command_log[prior:]] == (
        ["load_program"] if accept else [])
    press_start(win, clock)
    assert b.snapshot.program_state is ProgramState.RUNNING
