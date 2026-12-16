"""Compound jog against real LinuxCNC 2.9 SIM (config/sim/compound-jog-sim.hal).

The X wheel signal is driven with ``halcmd sets`` exactly as the panel would;
CompoundJog (the same controller the Manual tab uses) turns it into counts
for two axes. Run with tools/run_sim_tests.sh -k compound.
"""

from __future__ import annotations

import math
import time

import pytest

from tests.sim.test_sim_integration import (  # noqa: F401 - fixtures
    backend, ensure_on_and_homed, gets, ok, poll_for, sets, sim,
)
from machine.compound import ArcStart, CompoundJog, Quadrant
from machine.jog import JogMode


def _limits(b):
    return b.controller_files().limits


def _drive(b, jog, counts, seconds=3.0):
    """Turn the X wheel and keep the controller stepping like the GUI timer."""
    sets("mpg-x", int(gets("mpg-x")) + counts)
    return poll_for(b, seconds, lambda s: (jog.update(s), False)[1])


def _start(b, jog):
    assert jog.activate(b.poll()) == ""
    s = poll_for(b, 0.3, lambda s: (jog.update(s), jog.state == "active")[1])
    assert jog.state == "active", jog.reason
    return s


def test_compound_01_line_moves_two_axes_and_ignores_the_other_wheel(backend):
    b = backend
    ensure_on_and_homed(b)
    ok(b.set_jog_mode(JogMode.INCREMENTAL))
    ok(b.mdi("G53 G0 X5 Y5"))
    poll_for(b, 30, lambda s: s.at_rest and abs(s.axes[0].machine_in - 5) < 1e-6)
    sets("jog-select", 2)                              # 0.001 in per count
    poll_for(b, 0.3)
    jog = CompoundJog(b, lambda: _limits(b))
    jog.settings.plane, jog.settings.angle_deg = "XY", 30.0
    s0 = _start(b, jog)
    assert gets("compound-jog-inhibit") == "FALSE" and gets("compound-x-gain") == "1"
    x0, y0, z0 = (a.machine_in for a in s0.axes)
    sets("mpg-y", int(gets("mpg-y")) + 200)            # routed away: must not move Y
    s = _drive(b, jog, 400)                            # 0.4 in along 30 degrees
    assert s.axes[0].machine_in - x0 == pytest.approx(0.4 * math.cos(math.radians(30)), abs=0.0015)
    assert s.axes[1].machine_in - y0 == pytest.approx(0.4 * math.sin(math.radians(30)), abs=0.0015)
    assert s.axes[2].machine_in == pytest.approx(z0, abs=1e-9)
    jog.deactivate("test done")
    s1 = poll_for(b, 0.5)                              # switching back moves nothing
    assert [a.machine_in for a in s1.axes] == pytest.approx([a.machine_in for a in s.axes], abs=1e-9)
    assert gets("compound-x-gain") == "0" and gets("jog-enable") == "TRUE"
    sets("mpg-x", int(gets("mpg-x")) + 100)            # X wheel jogs X alone again
    s2 = poll_for(b, 2, lambda s: abs(s.axes[0].machine_in - s1.axes[0].machine_in - 0.1) < 1e-6)
    assert s2.axes[0].machine_in - s1.axes[0].machine_in == pytest.approx(0.1, abs=1e-6)
    assert s2.axes[1].machine_in == pytest.approx(s1.axes[1].machine_in, abs=1e-9)


def test_compound_02_arc_stays_on_the_circle(backend):
    b = backend
    ensure_on_and_homed(b)
    ok(b.mdi("G53 G0 X5 Y5 Z-1"))
    poll_for(b, 30, lambda s: s.at_rest and abs(s.axes[2].machine_in + 1) < 1e-6)
    sets("jog-select", 2)
    poll_for(b, 0.3)
    jog = CompoundJog(b, lambda: _limits(b))
    cfg = jog.settings
    cfg.plane, cfg.mode, cfg.radius_in = "XZ", "arc", 0.5
    cfg.quadrant, cfg.start = Quadrant.SE, ArcStart.A_END   # centre X4.5 Z-1
    _start(b, jog)
    for _ in range(4):
        s = _drive(b, jog, 150, seconds=1.5)
        r = math.hypot(s.axes[0].machine_in - 4.5, s.axes[2].machine_in + 1.0)
        assert r == pytest.approx(0.5, abs=0.002)
    assert s.axes[2].machine_in < -1.0 and s.axes[1].machine_in == pytest.approx(5.0, abs=1e-9)
    jog.deactivate("test done")


def test_compound_03_estop_ends_the_session_without_motion(backend):
    b = backend
    ensure_on_and_homed(b)
    sets("jog-select", 2)
    poll_for(b, 0.3)
    jog = CompoundJog(b, lambda: _limits(b))
    _start(b, jog)
    ok(b.estop())
    s = poll_for(b, 0.5, lambda s: (jog.update(s), jog.state == "off")[1])
    assert jog.state == "off" and gets("compound-x-gain") == "0"


def _thread_functions():
    out = halcmd_show_thread()
    return [line.split()[-1] for line in out.splitlines()
            if line.strip() and line.split()[0].isdigit()]


def halcmd_show_thread():
    from tests.sim.test_sim_integration import halcmd
    return halcmd("show", "thread", "servo-thread")


def test_compound_04_routing_runs_after_the_wheel_chain_and_before_motion(backend):
    names = _thread_functions()
    order = {n: i for i, n in enumerate(names)}
    for f in ("compound-x-sum", "compound-y-sum", "compound-z-sum", "compound-gate"):
        assert order["wheel-ready"] < order[f] < order["motion-controller"], names


def test_compound_05_back_to_back_polls_after_a_switch_move_nothing(backend):
    """Found by the SIM tester (R19): the inhibit was released on the very next
    poll, so two quick polls let a large wheel count jump become motion."""
    b = backend
    ensure_on_and_homed(b)
    ok(b.set_jog_mode(JogMode.INCREMENTAL))
    ok(b.mdi("G53 G0 X4 Y5"))
    poll_for(b, 30, lambda s: s.at_rest and abs(s.axes[0].machine_in - 4) < 1e-6)
    sets("jog-select", 1)                              # 0.0001 in per count
    poll_for(b, 0.3)
    sets("mpg-x", int(gets("mpg-x")) + 3000)           # large raw wheel count
    s0 = poll_for(b, 10, lambda s: s.at_rest and abs(s.axes[0].machine_in - 4.3) < 1e-6)
    assert abs(int(gets("mpg-x"))) >= 3000
    before = [a.machine_in for a in s0.axes]
    jog = CompoundJog(b, lambda: _limits(b))
    jog.settings.plane, jog.settings.angle_deg = "XY", 30.0
    assert jog.activate(b.poll()) == ""                # switch on
    for _ in range(2):
        jog.update(b.poll())                           # back to back, no sleep
    assert gets("compound-jog-inhibit") == "TRUE"      # still held off
    assert jog.state == "arming"                       # engine waits for the release
    s = poll_for(b, 0.5, lambda s: (jog.update(s), False)[1])
    assert jog.state == "active" and gets("compound-jog-inhibit") == "FALSE"
    assert [a.machine_in for a in s.axes] == pytest.approx(before, abs=1e-6)   # a jump is >= 1e-4
    jog.deactivate("test done")                        # switch off
    b.poll()
    b.poll()
    assert gets("compound-jog-inhibit") == "TRUE"
    s = poll_for(b, 0.5)
    assert gets("compound-jog-inhibit") == "FALSE"
    assert [a.machine_in for a in s.axes] == pytest.approx(before, abs=1e-6)   # a jump is >= 1e-4


@pytest.mark.parametrize("plane, quadrant, start, quarters", [
    ("XZ", Quadrant.SW, ArcStart.B_END, 2),
    ("XY", Quadrant.NW, ArcStart.B_END, 3),
    ("YZ", Quadrant.SE, ArcStart.A_END, 4),
])
def test_compound_05a_arc_spans_quarters_on_the_circle(backend, plane, quadrant, start, quarters):
    """Multi-quarter arc (SIM tester): the radius holds across the quarter
    boundaries, the arc clamps at the span end, and the wheel brings it back."""
    from machine.compound import PLANE_AXES, arc_geometry
    b = backend
    ensure_on_and_homed(b)
    ok(b.set_jog_mode(JogMode.INCREMENTAL))
    ok(b.mdi("G53 G0 X7 Y5 Z-1.5"))
    poll_for(b, 30, lambda s: s.at_rest and abs(s.axes[0].machine_in - 7) < 1e-6
             and abs(s.axes[2].machine_in + 1.5) < 1e-6)
    sets("jog-select", 2)                              # 0.001 in per count
    poll_for(b, 5, lambda s: gets("jog-enable") == "TRUE")   # back in manual after the MDI
    r = 0.2
    jog = CompoundJog(b, lambda: _limits(b))
    cfg = jog.settings
    cfg.plane, cfg.mode, cfg.radius_in = plane, "arc", r
    cfg.quadrant, cfg.start, cfg.quarters = quadrant, start, quarters
    a, bb = PLANE_AXES[plane]
    s0 = _start(b, jog)
    p0 = [ax.machine_in for ax in s0.axes]
    centre = jog.engine.arc.center
    wheel = f"mpg-{'xyz'[cfg.drive_axis]}"
    span_counts = int(round(quarters * math.pi / 2 * r / 0.001))
    worst = 0.0
    for _ in range(span_counts // 100 + 3):            # runs past the end: must clamp
        sets(wheel, int(gets(wheel)) + 100)
        poll_for(b, 0.3, lambda s: (jog.update(s), False)[1])
        s = poll_for(b, 3, lambda s: (jog.update(s), s.at_rest)[1])
        worst = max(worst, abs(math.hypot(s.axes[a].machine_in - centre[0],
                                          s.axes[bb].machine_in - centre[1]) - r))
    assert worst < 0.0015
    theta0, direction = arc_geometry(quadrant, start)
    end = theta0 + direction * quarters * math.pi / 2
    assert s.axes[a].machine_in == pytest.approx(centre[0] + r * math.cos(end), abs=0.0015)
    assert s.axes[bb].machine_in == pytest.approx(centre[1] + r * math.sin(end), abs=0.0015)
    other = 3 - a - bb
    assert s.axes[other].machine_in == pytest.approx(p0[other], abs=1e-6)
    assert jog.state == "active", jog.reason
    sets(wheel, int(gets(wheel)) - (span_counts + 400))
    s = poll_for(b, 12, lambda s: (jog.update(s), False)[1])
    for i in (a, bb):
        assert s.axes[i].machine_in == pytest.approx(p0[i], abs=0.0015)
    jog.deactivate("test done")
    poll_for(b, 0.5)


def test_compound_06_gui_exit_while_routed_leaves_direct_wheels(backend):
    """Runs last: it closes the shared backend."""
    b = backend
    ensure_on_and_homed(b)
    ok(b.mdi("G53 G0 X5 Y5"))
    poll_for(b, 30, lambda s: s.at_rest and abs(s.axes[0].machine_in - 5) < 1e-6)
    sets("jog-select", 2)
    poll_for(b, 0.3)
    jog = CompoundJog(b, lambda: _limits(b))
    _start(b, jog)
    s = _drive(b, jog, 100)
    x0, y0 = s.axes[0].machine_in, s.axes[1].machine_in
    b.close()                                  # GUI exits mid-session
    import linuxcnc
    st = linuxcnc.stat()
    time.sleep(0.2)
    st.poll()
    assert st.actual_position[0] == pytest.approx(x0, abs=1e-6)   # no jump on exit
    assert gets("compound-jog-inhibit") == "FALSE" and gets("compound-x-gain") == "0"
    sets("mpg-x", int(gets("mpg-x")) + 100)    # X wheel now jogs X directly
    time.sleep(1.5)
    st.poll()
    assert st.actual_position[0] - x0 == pytest.approx(0.1, abs=1e-6)
    assert st.actual_position[1] == pytest.approx(y0, abs=1e-6)
