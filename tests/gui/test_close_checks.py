"""Closing a display must detach late interpreter results without waiting."""
from threading import Event

from machine.program_check import ProgramCheck
from tests.gui.test_edit_check import attach
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401
from tests.gui.test_program_gate import checker, prog, sim, staged  # noqa: F401
from tests.gui.test_run_resume import ready_with_program


def test_close_during_editor_check(win, clock):
    entered, release = Event(), Event()

    def slow(text):
        entered.set()
        assert release.wait(5)
        return ProgramCheck(True, ok=True)

    attach(win, slow)
    make_ready(win, clock)
    ed = win.edit
    ed.set_text("G20\nM2\n")
    step(win, clock, .05)
    ed.start_check()
    future = ed._check_future
    try:
        assert entered.wait(2)
        assert ed._check_timer.isActive()
        win.close()
        assert not future.done()
        assert not ed._check_timer.isActive()
        assert ed._check_future is None
    finally:
        release.set()
    future.result(2)
    ed._collect_check()
    assert ed.last_check is None
    assert ed.check_available() == "display closed"


def test_close_during_loaded_check(sim, checker, clock, prog):
    ready_with_program(sim, clock, prog)
    checker.hold = Event()
    gate = sim.gate
    assert not gate.begin_check(sim.backend.snapshot)
    try:
        assert gate.checking
        sim.close()
        assert not gate.checking
        assert gate.on_result is None
        assert gate.passed is None
        assert gate.begin_check(sim.backend.snapshot) == "display closed"
    finally:
        checker.hold.set()
