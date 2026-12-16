"""Closing the main display permanently invalidates pending resume reviews."""
from PyQt5.QtCore import QTimer

from tests.gui.test_main_window import win  # noqa: F401
from tests.gui.test_run_resume import prog, ready_with_program  # noqa: F401


def test_close_inside_confirmation_cannot_arm(win, clock, prog):
    ready_with_program(win, clock, prog)
    win.run.spin_line.setValue(11)
    prior = win.gate.loaded
    history = list(win.backend.command_log)
    shown = []

    def accept_after_close(plan):
        shown.append(plan)
        win.close()
        return True

    win.run.confirm = accept_after_close
    assert win.run.request_resume() is None
    assert len(shown) == 1
    assert win.run.request_resume() is None
    assert len(shown) == 1
    assert win.gate.loaded is prior
    assert win.run.resume is None
    assert win.backend.command_log == history


def test_close_during_planning_discards_result(win, clock, prog, monkeypatch):
    from gui.run import run_tab

    ready_with_program(win, clock, prog)
    win.run.spin_line.setValue(11)
    monkeypatch.setattr(run_tab, "RESUME_WORKER_BYTES", 1)
    prior = win.gate.loaded
    history = list(win.backend.command_log)
    shown = []
    win.run.confirm = lambda plan: shown.append(plan) or False
    QTimer.singleShot(0, win.close)
    assert win.run.request_resume() is None
    assert not shown
    assert win.gate.loaded is prior
    assert win.run.resume is None
    assert win.backend.command_log == history
