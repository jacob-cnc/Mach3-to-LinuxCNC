"""Boss and corner cycles from outside (Codex clearance rules) against the mock.

Mock part: ``sim_block`` is the part grown by the tip radius (tip 0.2), with
its top as the gauge-line Z at which the tip reaches it. T99 is 2.5 long and
G54 is zero, so tip work Z = gauge Z - 2.5.
"""

from dataclasses import replace

import pytest

from machine.interface import ProbeInput, ToolEntry
from machine.probing import (
    BOSS, CORNER, Outside, ProbeSettings, clearance_key, confirm_obstruction, corner_point,
    fit_boss, outside_call_line, outside_points, probe_block_reason,
)
from tests.conftest import ready, run

from machine import constants as C

BOSS_BLOCK = (3.9, 6.1, 3.2, 5.4, -1.0)       # a 2.0 x 2.0 boss at (5.0, 4.3)


def setup(mock, clock, x, y, z=-0.2):
    if not mock.snapshot.all_homed:
        ready(mock, clock)
    mock.set_probe("I12", ProbeInput(present=True))
    assert mock.set_tool(ToolEntry(99, 2.5, 0.2, "work probe")).ok
    assert mock.change_tool(99).ok
    run(mock, clock, 0.05)
    assert mock.confirm_tool_change(99).ok
    assert mock.mdi(f"G53 G0 X{x} Y{y} Z{z}").ok
    run(mock, clock, 8.0)
    return mock.snapshot


TOP = -3.5          # tip work Z of the mock part top (gauge -1.0, T99 2.5 long)


def cycle(mock, clock, kind, outside, limit=400.0):
    if outside.obstruction_z_in is None:
        outside = confirm_obstruction(outside, mock.snapshot, TOP)
    st = ProbeSettings(outside=outside)
    r = mock.probe_cycle(kind, st)
    assert r.ok, r
    t = 0.0
    while t < limit:
        s = run(mock, clock, 0.5)
        t += 0.5
        if not s.probe_busy:
            return s.probe_result
    raise AssertionError("cycle did not finish")


def boss(size=2.0, margin=0.25):
    return Outside(size, margin, probe_z_in=-3.8, clear_z_in=-3.0)


def test_boss_centre_and_size_with_every_traverse_at_clearance(mock, clock):
    setup(mock, clock, 5.1, 4.2)
    mock.sim_block = BOSS_BLOCK
    lowest_outside = []
    orig = mock.poll

    def watch():
        s = orig()
        x, y, z = (a.machine_in for a in s.axes)
        inside = 3.9 + 0.01 < x < 6.1 - 0.01 and 3.2 + 0.01 < y < 5.4 - 0.01
        if inside:
            lowest_outside.append(z)
        return s
    mock.poll = watch
    res = cycle(mock, clock, BOSS, boss())
    assert res.ok, res
    fit = fit_boss(res.contacts, 0.2)
    assert fit.centre_work == (pytest.approx(5.0), pytest.approx(4.3))
    assert (fit.diameter_x, fit.diameter_y) == (pytest.approx(2.0), pytest.approx(2.0))
    s = mock.snapshot
    assert (s.axes[0].machine_in, s.axes[1].machine_in) == (pytest.approx(5.0),
                                                            pytest.approx(4.3))
    assert s.axes[2].machine_in == pytest.approx(-0.5)          # ends at clearance
    # over the part, the gauge line never went below the clearance (-0.5)
    assert min(lowest_outside) >= -0.5 - 1e-9
    assert s.offsets.wcs[0] == (0.0, 0.0, 0.0)                  # nothing written


def test_corner_from_outside(mock, clock):
    setup(mock, clock, 2.5, 1.5)
    mock.sim_block = (2.9, 9.0, 1.9, 9.0, -1.0)               # part from X 3, Y 2
    res = cycle(mock, clock, CORNER, Outside(0.5, 0.25, -3.8, -3.0, (1, 1)))
    assert res.ok, res
    assert corner_point(res.contacts, (1, 1), 0.2) == (pytest.approx(3.0), pytest.approx(2.0))
    s = mock.snapshot
    assert (s.axes[0].machine_in, s.axes[1].machine_in, s.axes[2].machine_in) == (
        pytest.approx(2.5), pytest.approx(1.5), pytest.approx(-0.5))


def test_obstructed_descent_stops_there_without_recovery(mock, clock):
    setup(mock, clock, 5.0, 4.3)
    mock.sim_block = (3.7, 6.3, 3.0, 5.6, -1.0)               # boss bigger than entered
    res = cycle(mock, clock, BOSS, boss(margin=0.1))          # approach X 6.2: on the part
    assert not res.ok and "obstructed" in res.error
    s = mock.snapshot
    assert s.axes[0].machine_in == pytest.approx(5.0 + 1.0 + 0.1 + 0.1)
    assert s.axes[2].machine_in > -1.3                        # stopped on top, not lifted
    assert not s.probe_busy and s.probe_select == 0


def test_a_probe_that_stays_in_contact_is_not_lifted(mock, clock):
    setup(mock, clock, 5.1, 4.2)
    mock.sim_block = BOSS_BLOCK
    st = ProbeSettings(outside=confirm_obstruction(boss(), mock.snapshot, TOP))
    assert mock.probe_cycle(BOSS, st).ok
    for _ in range(4000):
        s = run(mock, clock, 0.05)
        if mock._probe_run and mock._probe_run["phase"] == "retract":
            break
    mock.sim_stray.add("I12")                                 # stuck after the slow pass
    for _ in range(400):
        s = run(mock, clock, 0.5)
        if not s.probe_busy:
            break
    assert not s.probe_result.ok
    assert "still reads contact" in s.probe_result.error or "did not release" in \
        s.probe_result.error
    assert s.axes[2].machine_in == pytest.approx(-1.3)        # still at the probing depth


def test_whole_path_is_checked_before_motion(mock, clock):
    s = setup(mock, clock, 1.0, 4.3)                          # near X min
    st = ProbeSettings(outside=confirm_obstruction(boss(), s, TOP))
    why = probe_block_reason(s, mock.mode, mock.probe_config(), st, C.TRAVEL_IN, BOSS)
    assert "leaves X travel" in why
    s = setup(mock, clock, 5.0, 4.3)
    for o, text in ((boss(size=0), "rough size"), (boss(margin=2), "margin"),
                    (Outside(2, 0.25, -3.0, -3.8), "above the probing Z"),
                    (Outside(2, 0.25, -3.8, -0.5), "outside Z travel"),
                    (Outside(0.5, 0.25, -3.8, -3.0, (1, 0)), "which corner")):
        kind = CORNER if o.dirs != (1, 1) else BOSS
        o = confirm_obstruction(o, s, min(o.clear_z_in, o.probe_z_in) - 1)
        why = probe_block_reason(s, mock.mode, mock.probe_config(),
                                 ProbeSettings(outside=o), C.TRAVEL_IN, kind)
        assert text in why, (o, why)
    st = ProbeSettings(outside=confirm_obstruction(boss(), s, TOP))
    assert mock.spindle(1, 10000).ok
    s = run(mock, clock, 0.1)
    assert "spindle" in probe_block_reason(s, mock.mode, mock.probe_config(), st,
                                           C.TRAVEL_IN, BOSS)


def test_call_lines_in_both_units():
    st = ProbeSettings(outside=Outside(2.0, 0.25, -0.3, 0.2, (1, -1)))
    line = outside_call_line(BOSS, st, "G20", 0.2)
    assert line == ("o<mill_probe_boss> call [1.3500] [0.5000] [10.0000] [1.0000] "
                    "[0.0500] [-0.3000] [0.2000]")
    mm = outside_call_line(CORNER, replace(st, search_in=1.0), "G21", 0.2)
    assert mm.startswith("o<mill_probe_corner> call [1] [-1] [50.8000] [25.4000]")
    pts = outside_points(CORNER, (0.0, 0.0), st, 0.2)
    assert (0.0, -2.0) in pts and (2.0, 0.0) in pts


@pytest.mark.parametrize("metric", [False, True])
def test_obstruction_height_missing_equal_below_above(mock, clock, metric):
    """Codex 176cf91: clearance strictly above the highest obstruction."""
    s = setup(mock, clock, 5.0, 4.3)
    if metric:
        # The entry is held in inches whatever the program units: G21 must not
        # change the result or make the entry stale.
        assert mock.mdi("G21").ok
        s = run(mock, clock, 0.1)
    cfg = mock.probe_config()

    def why(h, o=boss()):
        oo = o if h == "missing" else confirm_obstruction(o, s, h)
        return probe_block_reason(s, mock.mode, cfg, ProbeSettings(outside=oo),
                                  C.TRAVEL_IN, BOSS)
    assert "highest stock, fixture or clamp" in why("missing")
    assert "must be above the highest obstruction" in why(-3.0)          # equal
    assert "must be above the highest obstruction" in why(-2.9)          # above clearance
    assert "not a number" in why(float("nan"))
    assert "not a number" in why(float("inf"))
    assert "must be above" in why(-76.2 / 25.4)                          # equal, via mm
    assert "must be above" in why(-3.0 - 1e-7)                           # equal to display
    assert why(-3.0 - 1e-4) == ""                                        # just below
    assert why(TOP) == ""


def test_obstruction_entry_goes_stale_on_setup_change(mock, clock):
    s = setup(mock, clock, 5.0, 4.3)
    cfg = mock.probe_config()
    st = ProbeSettings(outside=confirm_obstruction(boss(), s, TOP))
    reason = lambda s: probe_block_reason(s, mock.mode, cfg, st, C.TRAVEL_IN, BOSS)  # noqa
    assert reason(s) == ""
    assert mock.mdi("G0 X5.05").ok                    # moving the start is not a change
    s = run(mock, clock, 2.0)
    assert reason(s) == ""
    assert mock.set_work_offset("G54", {2: -0.1}).ok   # work frame
    s = run(mock, clock, 0.1)
    assert "enter it again" in reason(s)
    assert mock.set_work_offset("G54", {2: 0.0}).ok
    s = run(mock, clock, 0.1)
    assert reason(s) == ""                             # same setup again: same key
    assert mock.set_tool(ToolEntry(99, 2.6, 0.2, "work probe")).ok   # tool length
    s = run(mock, clock, 0.1)
    assert "enter it again" in reason(s)
    key = clearance_key(s)
    assert mock.set_tool(ToolEntry(99, 2.6, 0.25, "work probe")).ok  # tip size
    s = run(mock, clock, 0.1)
    assert clearance_key(s) != key


def test_the_cycle_refuses_a_stale_entry_without_moving(mock, clock):
    s = setup(mock, clock, 5.0, 4.3)
    st = ProbeSettings(outside=confirm_obstruction(boss(), s, TOP))
    assert mock.set_work_offset("G54", {2: -0.1}).ok
    s = run(mock, clock, 0.1)
    before = [a.machine_in for a in s.axes]
    r = mock.probe_cycle(BOSS, st)
    assert not r.ok and "enter it again" in r.reason
    s = run(mock, clock, 1.0)
    assert [a.machine_in for a in s.axes] == before and s.probe_select == 0
