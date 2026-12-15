from dataclasses import replace
from threading import Event

import pytest

from tests.gui.test_program_gate import (
    checker, finish, loaded_and_checked, prog, sim, staged, win,
)


@pytest.mark.parametrize("pending", [False, True])
def test_restored_setup_requires_new_check(sim, clock, checker, prog, pending):
    loaded_and_checked(sim, clock, prog)
    gate = sim.gate
    original = sim.backend.snapshot
    checker.hold = Event()
    try:
        if pending:
            assert gate.begin_check(original) == ""
        changed = replace(original, tool=original.tool + 1)
        gate.poll(changed)
        assert gate.start_block_reason(changed)
        gate.poll(original)
    finally:
        checker.hold.set()
    finish(sim, clock)
    assert gate.start_block_reason(original)
    assert gate.begin_check(original) == ""
    finish(sim, clock)
    assert gate.start_block_reason(original) == ""


def test_held_start_does_not_queue_across_check(sim, clock, checker, prog):
    from tests.gui.test_main_window import step
    from tests.gui.test_run_resume import press_start

    loaded_and_checked(sim, clock, prog)
    gate, backend = sim.gate, sim.backend
    checker.hold = Event()
    try:
        assert gate.begin_check(backend.snapshot) == ""
        backend.panel_buttons(start=True)
        step(sim, clock, 0.12)
        assert backend.snapshot.program_state.value == "idle"
    finally:
        checker.hold.set()
    finish(sim, clock)
    assert not gate.start_block_reason(backend.snapshot)
    step(sim, clock, 0.5)
    backend.panel_buttons(start=False)
    step(sim, clock, 0.1)
    assert backend.snapshot.program_state.value == "idle"
    press_start(sim, clock)
    assert backend.snapshot.program_state.value != "idle"


def test_checker_exception_revokes_prior_pass(sim, clock, prog):
    from concurrent.futures import wait
    from tests.gui.test_main_window import step

    loaded_and_checked(sim, clock, prog)
    gate = sim.gate

    def interrupted(*args, **kwargs):
        raise InterruptedError("interrupted check")

    gate.checker = interrupted
    assert gate.begin_check(sim.backend.snapshot) == ""
    assert not wait([gate._pending[2]], timeout=5).not_done
    step(sim, clock, 0.02)
    assert "interrupted check" in gate.start_block_reason(sim.backend.snapshot)
    assert gate.passed is None


def test_running_program_motion_does_not_post_a_failed_check(sim, clock, checker, prog):
    """The run's own motion changes the pose; that is not a setup change to report."""
    from tests.gui.test_main_window import step
    from tests.gui.test_run_resume import press_start

    loaded_and_checked(sim, clock, prog)
    results = []
    sim.gate.on_result = results.append
    press_start(sim, clock)
    for _ in range(10):
        step(sim, clock, 0.1)
        if sim.backend.snapshot.program_state.value == "running":
            break
    assert sim.backend.snapshot.program_state.value == "running"
    step(sim, clock, 0.5)                    # motion under way: pose differs
    assert results == []
    assert sim.gate.passed is not None
