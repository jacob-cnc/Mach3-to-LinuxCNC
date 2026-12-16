"""Compound jog: pure engine and the offline mock end to end."""

import math

import pytest

from machine import constants as C
from machine.compound import (
    ArcStart, CompoundEngine, CompoundJog, Quadrant, compound_block_reason, normalise_angle,
)
from machine.jog import JogMode
from tests.conftest import ready, run

BIG = ((-100, 100),) * 3


def test_linear_45_splits_counts_evenly():
    e = CompoundEngine()
    e.start("XY", "linear", (1.0, 1.0, 0.0), 0, BIG, angle_deg=45)
    step = None
    for raw in range(1, 101):
        step = e.step(raw, 0.001) or step
    dx, dy = e.pos[0] - 1.0, e.pos[1] - 1.0
    assert dx == pytest.approx(0.1 / math.sqrt(2), abs=0.001)
    assert dy == pytest.approx(dx, abs=0.001)
    assert step.totals[2] == 0 and e.pos[2] == 0.0
    assert e.distance == pytest.approx(0.1, abs=0.002)


@pytest.mark.parametrize("plane,axes", [("XZ", (0, 2)), ("YZ", (1, 2))])
def test_angle_is_counterclockwise_from_first_axis(plane, axes):
    e = CompoundEngine()
    e.start(plane, "linear", (0, 0, 0), 0, BIG, angle_deg=90)
    e.step(50, 0.01)
    assert e.pos[axes[0]] == pytest.approx(0.0) and e.pos[axes[1]] == pytest.approx(0.5)
    e.start(plane, "linear", (0, 0, 0), 0, BIG, angle_deg=180)
    e.step(-10, 0.01)                       # negative counts go back along the line
    assert e.pos[axes[0]] == pytest.approx(0.1)


def test_soft_limit_suppresses_both_axes():
    e = CompoundEngine()
    e.start("XY", "linear", (0.05, 5.0, 0.0), 0, ((0, 10), (0, 10), (-3, 0)), angle_deg=180)
    assert e.step(10, 0.01) is None          # X would go to -0.05
    assert e.pos == [0.05, 5.0, 0.0] and e.suppressed == 10


def test_arc_runs_one_quarter_and_clamps():
    e = CompoundEngine()
    e.start("XY", "arc", (2.0, 1.0, 0.0), 0, BIG, radius=1.0,
            quadrant=Quadrant.NE, start=ArcStart.A_END)
    assert e.arc.center == (1.0, 1.0)
    for raw in range(1, 400):                # far more than the quarter (1.571 in)
        e.step(raw, 0.01)
    assert e.pos[0] == pytest.approx(1.0, abs=0.01) and e.pos[1] == pytest.approx(2.0, abs=0.01)
    for x, y in [(e.pos[0], e.pos[1])]:
        assert math.hypot(x - 1.0, y - 1.0) == pytest.approx(1.0, abs=0.01)
    e.step(0, 0.01)                          # back to the start along the arc
    assert e.pos[0] == pytest.approx(2.0, abs=0.01) and e.pos[1] == pytest.approx(1.0, abs=0.01)


def test_arc_b_end_start_and_points_stay_on_circle():
    e = CompoundEngine()
    e.start("XZ", "arc", (0.0, 0.0, -1.0), 0, BIG, radius=0.5,
            quadrant=Quadrant.SW, start=ArcStart.B_END)
    assert e.arc.center == (0.0, -0.5)       # tool at the bottom end of the SW quarter
    for raw in range(1, 30):
        e.step(raw, 0.005)
        assert math.hypot(e.pos[0], e.pos[2] + 0.5) == pytest.approx(0.5, abs=0.006)
    assert e.pos[0] < 0                       # moving towards the -X end


def test_normalise_angle():
    assert normalise_angle(270) == -90 and normalise_angle(-180) == 180


def test_mock_compound_moves_both_axes_and_ignores_second_wheel(mock, clock):
    s = ready(mock, clock)
    run(mock, clock, 0.5)
    jog = CompoundJog(mock, lambda: C.TRAVEL_IN)
    jog.settings.plane, jog.settings.angle_deg = "XY", 45.0    # up-right from home (0, 0)
    s = mock.snapshot
    why = jog.activate(s)
    assert why == "" or "knob" in why
    if why:
        pytest.skip("mock knob not on a valid throw in this setup")
    start = [a.machine_in for a in s.axes]
    for _ in range(3):
        clock.advance(0.05)
        jog.update(mock.poll())
    assert jog.state == "active"
    mock.panel_turn(1, 40)                   # Y wheel: routed away, must not move Y
    mock.panel_turn(0, 20)                   # X wheel drives the path
    for _ in range(80):
        clock.advance(0.05)
        jog.update(mock.poll())
    s = mock.snapshot
    dx = s.axes[0].machine_in - start[0]
    dy = s.axes[1].machine_in - start[1]
    # knob throw 2 = 0.001 in per count: 20 counts = 0.020 in along 45 degrees.
    assert dx == pytest.approx(0.02 / math.sqrt(2), abs=0.0015)
    assert dy == pytest.approx(dx, abs=0.0015)   # the Y wheel (40 counts) was ignored
    assert s.axes[2].machine_in == pytest.approx(start[2])
    jog.deactivate()
    assert jog.state == "off"
    before = [a.machine_in for a in mock.snapshot.axes]
    run(mock, clock, 0.2)                    # switching back moves nothing
    assert [a.machine_in for a in mock.snapshot.axes] == pytest.approx(before)
    mock.panel_turn(0, 10)                   # X wheel jogs X alone again
    run(mock, clock, 2.0)
    after = [a.machine_in for a in mock.snapshot.axes]
    assert after[0] - before[0] == pytest.approx(0.01) and after[1] == pytest.approx(before[1])


def test_interlock_ends_the_session(mock, clock):
    ready(mock, clock)
    run(mock, clock, 0.5)
    jog = CompoundJog(mock, lambda: C.TRAVEL_IN)
    assert jog.activate(mock.snapshot) == ""
    run(mock, clock, 0.1)
    mock.estop()
    jog.update(mock.poll())
    assert jog.state == "off" and jog.reason
    assert mock._compound_axes == ()


def test_velocity_mode_refuses_compound(mock, clock):
    ready(mock, clock)
    mock.set_jog_mode(JogMode.VELOCITY)
    run(mock, clock, 0.2)
    assert "Incremental" in compound_block_reason(mock.snapshot)


def test_session_ends_when_the_machine_leaves_the_path(mock, clock):
    ready(mock, clock)
    run(mock, clock, 0.5)
    jog = CompoundJog(mock, lambda: C.TRAVEL_IN)
    assert jog.activate(mock.snapshot) == ""
    for _ in range(3):
        clock.advance(0.05)
        jog.update(mock.poll())
    mock.panel_turn(0, 20)
    for _ in range(40):
        clock.advance(0.05)
        jog.update(mock.poll())
    assert jog.state == "active"
    jog.engine.pos[0] += 0.01                 # simulate counts lost by motion
    clock.advance(0.05)
    jog.update(mock.poll())
    assert jog.state == "off" and "off the path" in jog.reason


def test_hal_scale_mismatch_ends_the_session(mock, clock):
    ready(mock, clock)
    run(mock, clock, 0.5)
    jog = CompoundJog(mock, lambda: C.TRAVEL_IN)
    assert jog.activate(mock.snapshot) == ""
    mock.jog_scale_in = lambda: 0.5           # HAL applies a different scale
    for _ in range(3):
        clock.advance(0.05)
        jog.update(mock.poll())
    assert jog.state == "off" and "HAL jog scale" in jog.reason


def test_target_on_the_limit_is_refused_with_margin():
    e = CompoundEngine()
    e.start("XY", "linear", (9.99, 5.0, 0.0), 0, ((0, 10), (0, 10), (-3, 0)), angle_deg=0)
    assert e.step(1, 0.01) is None            # lands exactly on X max
    assert e.step(0, 0.01) is not None        # and back off it is fine


def test_engine_waits_while_the_route_switch_is_settling(mock, clock):
    ready(mock, clock)
    run(mock, clock, 0.5)
    jog = CompoundJog(mock, lambda: C.TRAVEL_IN)
    settling = [True]
    mock.compound_settling = lambda: settling[0]
    if jog.activate(mock.snapshot):
        pytest.skip("mock knob not on a valid throw in this setup")
    for _ in range(3):
        clock.advance(0.01)
        jog.update(mock.poll())
    assert jog.state == "arming"             # counts written now would be absorbed
    settling[0] = False
    jog.update(mock.poll())
    assert jog.state == "active"



def test_live_limits_compound_to_throws_1_to_3(mock, clock):
    """Jacob 2026-12-16 22:43Z: throw 4 is refused on the real machine."""
    from dataclasses import replace
    from machine.compound import LIVE_MAX_THROW, max_throw_for
    from machine.interface import OperatingMode
    ready(mock, clock)
    s = mock.snapshot
    s = replace(s, panel=replace(s.panel, jog_mode=JogMode.INCREMENTAL,
                                 pending_jog_mode=None, knob_detent=4, jog_block_reason=""))
    assert "throw" not in compound_block_reason(s)            # SIM keeps all four
    assert "throws 1-3" in compound_block_reason(s, LIVE_MAX_THROW)
    s3 = replace(s, panel=replace(s.panel, knob_detent=3))
    assert compound_block_reason(s3, LIVE_MAX_THROW) == ""

    class Live:
        mode = OperatingMode.LIVE
    assert max_throw_for(Live()) == 3 and max_throw_for(mock) == 4


@pytest.mark.parametrize("quadrant", list(Quadrant))
@pytest.mark.parametrize("start", list(ArcStart))
@pytest.mark.parametrize("quarters", [1, 2, 3, 4])
def test_arc_spans_one_to_four_quarters(quadrant, start, quarters):
    """Jacob 2026-12-16 23:07Z: a mill arc may travel 1 to 4 quarters."""
    e = CompoundEngine()
    e.start("XY", "arc", (2.0, 1.0, 0.0), 0, BIG, radius=1.0,
            quadrant=quadrant, start=start, quarters=quarters)
    cx, cy = e.arc.center
    span = quarters * math.pi / 2
    raw = 0
    for _ in range(int(span / 0.01) + 50):   # far more counts than the span
        raw += 1
        e.step(raw, 0.01)
        assert math.hypot(e.pos[0] - cx, e.pos[1] - cy) == pytest.approx(1.0, abs=0.011)
    assert e.arc.u == pytest.approx(span)
    end = e.arc.point(span)
    assert (e.pos[0], e.pos[1]) == pytest.approx(end, abs=0.011)
    # The first quarter is the chosen one: just past the start lies inside it.
    qa, qb = e.arc.point(0.3)
    sa, sb = quadrant.value
    assert (qa - cx) * sa > 0 and (qb - cy) * sb > 0
    if quarters == 4:
        assert end == pytest.approx((2.0, 1.0), abs=1e-9)      # full circle


def test_arc_rejects_bad_quarter_count():
    e = CompoundEngine()
    for q in (0, 5):
        with pytest.raises(ValueError):
            e.start("XY", "arc", (0, 0, 0), 0, BIG, radius=1.0, quarters=q)
