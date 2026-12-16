"""A transient loss between polls must invalidate accumulated wheel counts."""
import pytest

from machine.interface import StatusInput
from machine.jog import JogMode
from machine.mock_backend import MockBackend
from tests.conftest import FakeClock, ready, run


@pytest.mark.parametrize("fault", ["stale", "status", "disconnect"])
@pytest.mark.parametrize("polled", [False, True])
@pytest.mark.parametrize("mode", list(JogMode))
@pytest.mark.parametrize("axis", range(3))
def test_wheel_recovery(fault, polled, mode, axis):
    for detent in range(1, 7):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        ready(backend, clock)
        assert backend.set_jog_mode(mode).ok
        backend.panel_set_knob(detent)
        before = run(backend, clock, .3)
        direction = -1 if axis == 2 else 1
        if fault == "stale":
            backend.inject_stale(True)
        elif fault == "status":
            backend.set_status("I14", StatusInput(True, True, False))
        else:
            backend.disconnect()
        backend.panel_turn(axis, 4 * direction)
        if polled:
            assert run(backend, clock, .1).axes == before.axes
        if fault == "stale":
            backend.inject_stale(False)
        elif fault == "status":
            backend.set_status("I14", before.statuses["I14"])
        else:
            backend.reconnect()
        assert run(backend, clock, .3).axes == before.axes, detent
        if detent > 4:
            backend.panel_set_knob(2)
            assert run(backend, clock, .3).axes == before.axes
        backend.panel_turn(axis, direction)
        after = run(backend, clock, .1)
        assert direction * (after.axes[axis].machine_in - before.axes[axis].machine_in) > 0
