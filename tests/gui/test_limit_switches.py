"""Limit switches (OEM manual: two per axis on one shared home/limit input).

A made switch drops power and the axis's home; recovery is Override Limits,
Machine On, jog off with the wheel, then Home All."""

from machine.interface import PowerState
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401


def test_limit_trip_and_recovery_through_the_manual_tab(win, clock):
    make_ready(win, clock)
    b, m = win.backend, win.manual
    assert not m.btn_override.isEnabled() and m.btn_home.isEnabled()
    b.inject_limit(0, True)
    step(win, clock, 0.1)
    s = b.snapshot
    assert s.power is PowerState.OFF and not s.axes[0].homed and s.axes[0].on_limit
    assert m.homed_chips[0].text() == "X LIMIT"
    assert "Override Limits" in m.lbl_limits.text()
    r = b.machine_on()
    assert not r.ok and "override limits" in r.reason
    assert not m.btn_home.isEnabled() and "jog off" in m.btn_home.toolTip()
    assert m.btn_override.isEnabled()
    m.btn_override.click()
    step(win, clock, 0.1)
    assert b.snapshot.limits_overridden and "overridden" in m.lbl_limits.text()
    assert b.machine_on().ok
    step(win, clock, 0.1)
    b.inject_limit(0, False)                       # jogged off the switch
    step(win, clock, 0.1)
    s = b.snapshot
    assert not s.limits_overridden and m.homed_chips[0].text() == "X"
    assert m.btn_home.isEnabled() and not m.btn_override.isEnabled()
    m.btn_home.click()
    step(win, clock, 1.5)
    assert b.snapshot.all_homed


def test_override_is_refused_without_a_made_switch(win, clock):
    make_ready(win, clock)
    r = win.backend.override_limits()
    assert not r.ok and "no limit switch" in r.reason
