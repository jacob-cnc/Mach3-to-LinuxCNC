"""Program replacement must be refused even when called outside the editor."""
import pytest

from machine.cycle import ProgramState
from machine.interface import CommandStatus, OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini


@pytest.mark.parametrize("state", [
    ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT, ProgramState.IDLE,
])
def test_load_during_cycle(tmp_path, state):
    mod, stat, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    stat.task_state = mod.STATE_ON
    stat.task_mode = mod.MODE_AUTO
    stat.file = "current.ngc"
    if state in (ProgramState.PAUSED, ProgramState.STEP_WAIT):
        stat.interp_state = mod.INTERP_PAUSED
    elif state is ProgramState.RUNNING:
        stat.interp_state = 2  # interpreter reading
    cmd = mod.command()
    cmd.program_open = lambda path: calls.append(("open", path))
    mod.command = lambda: cmd
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    backend.poll()
    backend._comp = {"mill-single-block": state is ProgramState.STEP_WAIT}
    backend._bound = set(backend._comp)
    snap = backend.poll()
    assert snap.connected and snap.program_state is state
    calls.clear()
    result = backend.load_program("other.ngc")
    if state is ProgramState.IDLE:
        assert result.ok and ("open", "other.ngc") in calls
    else:
        assert calls == []
        assert result.status is CommandStatus.REJECTED
        assert result.reason == "program active"


@pytest.mark.parametrize("phase", ["before_mode", "during_wait"])
@pytest.mark.parametrize("field, value", [
    ("interp_state", 2), ("paused", True), ("queue", 1), ("inpos", False),
])
def test_activity_after_idle_snapshot(tmp_path, phase, field, value):
    mod, stat, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    stat.task_state = mod.STATE_ON
    stat.task_mode = mod.MODE_AUTO
    stat.file = "current.ngc"
    cmd = mod.command()
    cmd.program_open = lambda path: calls.append(("open", path))

    def wait(timeout):
        if phase == "during_wait":
            setattr(stat, field, value)
        return 0

    cmd.wait_complete = wait
    mod.command = lambda: cmd
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert backend.poll().program_state is ProgramState.IDLE
    calls.clear()
    if phase == "before_mode":
        setattr(stat, field, value)
    result = backend.load_program("replacement.ngc")
    assert calls == ([] if phase == "before_mode" else [("mode", mod.MODE_AUTO)])
    assert result.status is CommandStatus.REJECTED
    assert result.reason == "program active"


@pytest.mark.parametrize("event", ["unconfirmed", "lost", "delayed"])
def test_load_requires_fresh_auto_acknowledgement(tmp_path, event):
    mod, stat, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    stat.task_state = mod.STATE_ON
    now = [1.0]
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod, clock=lambda: now[0])
    backend.poll()
    calls.clear()

    def wait(timeout):
        if event != "unconfirmed":
            stat.task_mode = mod.MODE_AUTO
        stat.fail = event == "lost"
        if event == "delayed":
            now[0] += 2
        return 0

    backend._cmd.wait_complete = wait
    backend._cmd.program_open = lambda path: calls.append(("open", path))
    result = backend.load_program("replacement.ngc")
    assert calls == [("mode", mod.MODE_AUTO)]
    assert result.status is CommandStatus.REJECTED
    assert result.reason == {"unconfirmed": "AUTO mode not confirmed",
                             "lost": "not connected", "delayed": "stale status"}[event]
    assert backend.snapshot.connected == (event != "lost")
