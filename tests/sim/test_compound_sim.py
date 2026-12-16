"""Compound jog against real LinuxCNC 2.9 SIM (config/sim/compound-jog-sim.hal).

The X wheel signal is driven with ``halcmd sets`` exactly as the panel would;
CompoundJog (the same controller the Manual tab uses) turns it into counts
for two axes. Run with tools/run_sim_tests.sh -k compound.
"""

from __future__ import annotations

import math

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
