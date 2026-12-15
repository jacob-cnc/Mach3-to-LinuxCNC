"""Compare the mock's coordinated feed path before, during and after hold."""
import math

import pytest

from machine.cycle import ProgramState
from tests.conftest import ready, run
from tests.backend.test_mock_backend import start_program


@pytest.mark.parametrize("units,k", [("G20", 1), ("G21", 25.4)])
@pytest.mark.parametrize("target", [(1.2, .6, 0), (1.2, .6, -.3), (.3, .6, -1.2)])
def test_diagonal_hold(mock, clock, tmp_path, units, k, target):
    ready(mock, clock)
    words = " ".join(f"{axis}{k*v:.6f}" for axis, v in zip("XYZ", target))
    path = tmp_path / "diagonal.ngc"
    path.write_text(f"{units} G90\nG1 {words} F{60*k}\nM2\n")
    assert mock.load_program(str(path)).ok
    start_program(mock, clock)
    run(mock, clock, .25)
    length = math.hypot(*target)
    direction = tuple(v / length for v in target)

    def sample():
        clock.advance(.005)
        snap = mock.poll()
        pos = tuple(a.machine_in for a in snap.axes)
        along = sum(p*d for p, d in zip(pos, direction))
        error = math.dist(pos, [along*d for d in direction])
        assert error < 1e-9, (snap.program_state, pos, error)
        assert -1e-9 <= along <= length + 1e-9
        return snap, along

    mock.panel_buttons(pause=True)
    held = [sample() for _ in range(60)]
    assert held[-1][0].program_state is ProgramState.PAUSED
    assert held[-1][0].at_rest
    assert 0 < held[-1][1] < length
    assert held[-1][1] == held[-10][1]
    assert any(s.program_state is ProgramState.PAUSED and not s.at_rest for s, _ in held)
    mock.panel_buttons(pause=False)
    run(mock, clock, .1)
    mock.panel_buttons(start=True)
    resumed = [sample() for _ in range(20)]
    mock.panel_buttons(start=False)
    resumed.extend(sample() for _ in range(400))
    trace = [distance for _, distance in held + resumed]
    assert all(a <= b + 1e-9 for a, b in zip(trace, trace[1:]))
    final = resumed[-1][0]
    assert final.program_state is ProgramState.IDLE
    assert tuple(a.machine_in for a in final.axes) == pytest.approx(target, abs=1e-9)


@pytest.mark.parametrize("sign", [-1, 1])
def test_hold_stops_at_corner_without_entering_next_segment(mock, sign):
    start = (2., 2., -1.)
    velocity = (sign * .8, sign * .6, 0.)
    corner = tuple(p + .001*v for p, v in zip(start, velocity))
    path = [corner, (3., 3., -1.)]
    mock._path = path.copy()
    for axis, pos, speed in zip(mock._axes, start, velocity):
        axis.pos, axis.vel = pos, speed
    mock._step_program_hold(.02)
    mock._step_program_hold(.02)
    assert tuple(a.pos for a in mock._axes) == corner
    assert all(not a.moving for a in mock._axes)
    assert mock._path == path


def test_reverse_braking_uses_limiting_axis(mock):
    # Unit direction (-0.6, 0, 0.8), Z limits path deceleration to 10 / 0.8.
    mock._path = [(1.4, 2., -1.2)]
    for axis, pos, speed in zip(mock._axes, (2., 2., -2.), (-.6, 0., .8)):
        axis.pos, axis.vel = pos, speed
    mock._step_program_hold(.04)
    assert [a.vel for a in mock._axes] == pytest.approx([-.3, 0, .4])
    mock._step_program_hold(.1)
    assert [a.pos for a in mock._axes] == pytest.approx([1.976, 2., -1.968])
    assert all(not a.moving for a in mock._axes)
