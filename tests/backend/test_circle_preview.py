"""Check the offline XY preview and mock with independent analytic extrema."""
import math

import pytest

from machine.gcode_sim import arc_points, line_segments, read_program
from machine.program_subset import scan
from tests.backend.test_mock_backend import _start
from tests.conftest import ready, run


@pytest.mark.parametrize("code,scale", [("G20", 1), ("G21", 25.4)])
@pytest.mark.parametrize("direction,sign", [("G2", -1), ("G3", 1)])
@pytest.mark.parametrize("endpoint", [False, True])
def test_circle(code, scale, direction, sign, endpoint):
    xy = f"X{2 * scale} Y{scale}"
    text = (f"{code} G17 G90 G91.1 G94 G54\nG0 {xy}\n"
            f"{direction} {xy if endpoint else ''} I-{scale} F10\nI-{scale}\nM2\n")
    assert scan(text).ok
    blocks = read_program(text)
    assert not any(block.unsupported for block in blocks)
    segments = line_segments(blocks)
    assert [line for _, _, line in segments] == [2, 3, 4]
    for kind, points, _ in segments[1:]:
        assert kind == "arc"
        assert points[0] == points[-1]
        assert sign * (points[1][1] - 1) > 0
        for x, y, z in points:
            assert math.hypot(x - 1, y - 1) == pytest.approx(1)
            assert z == 0
        for axis in (0, 1):
            values = [p[axis] for p in points]
            assert min(values) == pytest.approx(0, abs=1e-12)
            assert max(values) == pytest.approx(2)


@pytest.mark.parametrize("direction,sign", [("G2", -1), ("G3", 1)])
def test_semicircle(direction, sign):
    arc = read_program(f"G0 X1 Y0\n{direction} X-1 Y0 I-1 F10")[1].moves[0]
    ys = [sign * y for _, y, _ in arc.points]
    assert max(ys) == pytest.approx(1)
    assert min(ys) >= -1e-12


@pytest.mark.parametrize("end", ["", "X1.999 Y1"])
def test_mock_sees_negative_x_extreme(mock, clock, tmp_path, end):
    ready(mock, clock)
    p = tmp_path / "circle.ngc"
    p.write_text(f"G20 G17 G90 G94 G54\nG0 X1.999 Y1\nG3 {end} I-1 F12\nM2\n")
    assert mock.load_program(str(p)).ok
    _start(mock, clock)
    messages = []
    for _ in range(400):
        messages.extend(run(mock, clock, .02).messages)
    assert any("X beyond soft limit" in m for m in messages), messages


@pytest.mark.parametrize("cw", [False, True])
def test_signed_zero_circle(cw):
    start = (-1., -0. if cw else 0., 0.)
    end = (-1., 0. if cw else -0., 0.)
    points = arc_points(start, end, 1., 0., cw)
    assert points[-1] == end
    assert max(x for x, _, _ in points) == pytest.approx(1)
    assert (points[0][1] > 0) == cw


@pytest.mark.parametrize("cw", [False, True])
def test_short_sweep_crossing_positive_x(cw):
    start = (.8, .6 if cw else -.6, 0.)
    end = (.8, -start[1], 0.)
    points = arc_points(start, end, -.8, -start[1], cw)
    assert points[-1] == end
    assert min(x for x, _, _ in points) >= .8 - 1e-12
    assert max(x for x, _, _ in points) == pytest.approx(1)
    assert all(abs(y) <= .6 + 1e-12 for _, y, _ in points)
