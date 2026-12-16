"""P4.5 elapsed time at polling and command boundaries, fake bindings only."""
import pytest

from machine.interface import Freshness, OperatingMode
from machine.live_backend import LiveBackend, STALE_AFTER_S
from tests.backend.test_live_backend import fake_linuxcnc, write_ini
from tests.backend.test_unavailable_machine import _assert_refused, STOPS


@pytest.fixture
def link(tmp_path):
    now = [100.0]
    mod, st, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    mod.SPINDLE_OFF = 0
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod, clock=lambda: now[0])
    b._cmd.abort = lambda: calls.append("abort")
    b._cmd.spindle = lambda direction: calls.append("spindle-off")
    st.task_state = mod.STATE_ON
    assert b.poll().freshness is Freshness.FRESH
    calls.clear()
    return b, now, st, calls


def test_command_after_timer_gap_without_reading_snapshot(link, tmp_path):
    b, now, st, calls = link
    now[0] += STALE_AFTER_S + .01
    _assert_refused(b, tmp_path, calls, skip=STOPS)
    assert b.snapshot.freshness is Freshness.STALE
    assert not calls
    st.task_state = b._lc.STATE_OFF
    b._comp = {"estop-ok": True, "vfd-fault": False,
               "estop-ok-valid": True, "vfd-fault-valid": True}
    b._bound = set(b._comp)
    assert b.poll().freshness is Freshness.FRESH
    assert b.machine_on().ok


def test_slow_poll_cannot_auto_switch_mode_or_repeat_events(link):
    b, now, st, calls = link
    messages = iter([(1, "first"), None])
    b._err.poll = lambda: next(messages, None)
    assert b.poll().messages == ("first",)
    st.task_mode = b._lc.MODE_AUTO
    st.poll = lambda: now.__setitem__(0, now[0] + STALE_AFTER_S + .01)
    s = b.poll()
    assert s.freshness is Freshness.STALE and not s.messages
    assert not b.machine_on().ok and not calls
    st.poll = lambda: None
    st.task_mode = b._lc.MODE_MANUAL
    assert b.poll().freshness is Freshness.FRESH


def test_age_boundary_and_stop_exceptions(link):
    b, now, st, calls = link
    now[0] += STALE_AFTER_S
    assert b.snapshot.freshness is Freshness.FRESH
    now[0] += .001
    assert b.snapshot.freshness is Freshness.STALE
    assert b.machine_off().ok and b.abort().ok and b.estop().ok and b.spindle(0, 0).ok
    assert len(calls) == 4


def test_closed_backend_refuses_before_next_poll(link):
    b, now, st, calls = link
    b.close()
    assert not b.machine_on().ok
    assert not b.spindle(0, 0).ok
    assert not calls


def test_expiry_during_snapshot_build_blocks_mode_return(link):
    b, now, st, calls = link
    st.task_mode = b._lc.MODE_AUTO
    build = b._build

    def slow_build(timestamp):
        s = build(timestamp)
        now[0] += STALE_AFTER_S + .01
        return s

    b._build = slow_build
    assert b.poll().freshness is Freshness.STALE
    assert not b.machine_on().ok and not calls
