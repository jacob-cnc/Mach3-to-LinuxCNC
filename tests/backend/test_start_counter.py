"""Offline panel counter tests. No LinuxCNC or physical I/O."""
import pytest

from machine.interface import OperatingMode
from machine.live_backend import LiveBackend, STALE_AFTER_S
from tests.backend.test_live_backend import fake_linuxcnc, write_ini


@pytest.fixture
def panel(tmp_path):
    now = [100.]
    mod, st, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    mod.AUTO_RUN = 1
    st.task_state = mod.STATE_ON
    st.file = "fixture.ngc"
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod, clock=lambda: now[0])
    b._cmd.auto = lambda *args: calls.append("run")
    pins = {"estop-ok": True, "estop-ok-valid": True, "vfd-fault": False,
            "vfd-fault-valid": True, "mill-start-request": 0}
    b._comp = pins
    b._bound = set(pins)
    return b, st, calls, pins, now


def press(panel, number):
    b, st, calls, pins, now = panel
    pins["mill-start-request"] = number
    return b.poll().pending_start_request


@pytest.mark.parametrize("baseline", [0, 5])
def test_counter_at_attachment_never_starts(panel, baseline):
    b, _, calls, _, _ = panel
    assert not b.run_program(press(panel, baseline)).ok
    assert not calls
    assert b.run_program(press(panel, baseline + 1)).ok
    assert calls.count("run") == 1


def test_request_consumed_only_once(panel):
    b, _, calls, _, _ = panel
    b.poll()
    assert b.run_program(press(panel, 1)).ok
    b.poll()
    assert not b.run_program(1).ok
    assert calls.count("run") == 1


@pytest.mark.parametrize("event", ["gap", "lost", "jump", "restart", "file", "unhomed"])
def test_no_replay_after_interruption(panel, event):
    b, st, calls, pins, now = panel
    press(panel, 3)
    n = 4
    if event == "gap":
        now[0] += STALE_AFTER_S + 1
    elif event == "lost":
        del pins["mill-start-request"]
        b.poll()
    elif event == "jump":
        n = 6
    elif event == "restart":
        n = 1
    elif event == "file":
        press(panel, n)
        st.file = "other.ngc"
    elif event == "unhomed":
        st.homed = (1, 1, 0)
    assert not b.run_program(press(panel, n)).ok
    assert not calls
    st.homed = (1, 1, 1)
    b.poll()
    assert not b.run_program(n).ok
    assert b.run_program(press(panel, n + 1)).ok


@pytest.mark.parametrize("event", ["abort", "ack_timeout", "reload", "changed_tool"])
def test_intervening_command_or_setup_invalidates_press(panel, event):
    b, st, calls, pins, now = panel
    b.poll()
    press(panel, 1)
    if event == "abort":
        b._cmd.abort = lambda: calls.append("abort")
        assert b.abort().ok
    elif event == "ack_timeout":
        b._cmd.wait_complete = lambda timeout: -1
        assert not b.run_program(1).ok
        b._cmd.wait_complete = lambda timeout: 0
    elif event == "reload":
        b._cmd.mode = lambda mode: setattr(st, "task_mode", mode)
        b._cmd.program_open = lambda path: calls.append("open")
        assert b.load_program(st.file).ok
    else:
        st.tool_in_spindle = 2
        b.poll()
    assert not b.run_program(1).ok
    assert "run" not in calls
    assert b.run_program(press(panel, 2)).ok
