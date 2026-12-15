"""Offline panel recovery. No HAL bindings or physical devices."""
import pytest

from machine.cycle import ProgramState as State
from machine.interface import StatusInput
from tests.conftest import ready, run


def press(mock, clock, key):
    mock.panel_buttons(**{key: True})
    run(mock, clock, .1)
    mock.panel_buttons(**{key: False})
    return run(mock, clock, .1)


def start(mock, clock, tmp_path):
    ready(mock, clock)
    path = tmp_path / "mock.ngc"
    path.write_bytes(b"G20 G90\nG1 X1 F10\nG1 Y1\nM2\n")
    assert mock.load_program(str(path)).ok
    request = press(mock, clock, "start").pending_start_request
    assert mock.run_program(request).ok
    assert run(mock, clock, .3).program_state is State.RUNNING


@pytest.mark.parametrize("state", [State.IDLE, State.PAUSED, State.STEP_WAIT])
@pytest.mark.parametrize("duration", [.02, .20])
@pytest.mark.parametrize("fault", ["stale", "missing", "unknown", "unhealthy"])
def test_blocked_start_requires_release_after_recovery(mock, clock, tmp_path, state, duration, fault):
    if state is State.IDLE:
        ready(mock, clock)
    else:
        start(mock, clock, tmp_path)
        assert press(mock, clock, "pause").program_state is State.PAUSED
        if state is State.STEP_WAIT:
            assert mock.set_single_block(True).ok
    before = run(mock, clock, .1)
    assert before.program_state is state
    count = before.pending_start_request
    if fault == "stale":
        mock.inject_stale(True)
    else:
        mock.set_status("I14", {"missing": StatusInput(), "unknown": StatusInput(True, True),
                                "unhealthy": StatusInput(True, True, False)}[fault])
    mock.panel_buttons(start=True)
    run(mock, clock, duration)
    mock.inject_stale(False)
    mock.set_status("I14", StatusInput(True, True, True))
    recovered = run(mock, clock, .2)
    assert recovered.pending_start_request == count
    assert recovered.program_state is state
    assert recovered.axes == before.axes
    mock.panel_buttons(start=False)
    run(mock, clock, .1)
    after = press(mock, clock, "start")
    if state is State.IDLE:
        assert after.pending_start_request == count + 1
    else:
        assert after.program_state is State.RUNNING
        assert after.axes[0].machine_in > before.axes[0].machine_in


def test_pause_still_holds_during_stale_status(mock, clock, tmp_path):
    start(mock, clock, tmp_path)
    mock.inject_stale(True)
    mock.panel_buttons(start=True, pause=True)
    run(mock, clock, .2)
    mock.inject_stale(False)
    mock.panel_buttons(pause=False)
    assert run(mock, clock, .2).program_state is State.PAUSED


@pytest.mark.parametrize("fault", ["disconnect", "missing", "stale"])
def test_request_waiting_for_validation_expires_on_fault(mock, clock, tmp_path, fault):
    ready(mock, clock)
    path = tmp_path / "draft.ngc"
    path.write_bytes(b"G20 G90\nG1 X1 F10\nM2\n")
    assert mock.load_program(str(path)).ok
    request = press(mock, clock, "start").pending_start_request
    assert request > 0
    if fault == "disconnect":
        mock.disconnect()
        mock.reconnect()
    elif fault == "missing":
        mock.set_status("I14", StatusInput())
        mock.set_status("I14", StatusInput(True, True, True))
    else:
        mock.inject_stale(True)
        mock.inject_stale(False)
    run(mock, clock, .1)
    assert not mock.run_program(request).ok
    assert run(mock, clock, .1).program_state is State.IDLE
    new = press(mock, clock, "start").pending_start_request
    assert new == request + 1
    assert mock.run_program(new).ok
