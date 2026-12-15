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
