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


@pytest.mark.parametrize("positive_home, direction", [(True, -1), (False, 1)])
def test_coarse_increment_does_not_travel_to_limit(positive_home, direction):
    clock = FakeClock()
    backend = MockBackend(clock=clock, positive_home=positive_home)
    ready(backend, clock)
    assert backend.set_jog_mode(JogMode.INCREMENTAL).ok
    backend.panel_set_knob(4)
    start = run(backend, clock, .3).axes[0].machine_in
    assert start == (15.5 if positive_home else 0.)
    backend.panel_turn(0, 400 * direction)
    assert run(backend, clock, .5).axes[0].machine_in == start
    backend.panel_turn(0, direction)
    assert run(backend, clock, 1.).axes[0].machine_in == pytest.approx(start + .1 * direction)
