"""An idle interpreter does not prove an AUTO job has drained."""
import pytest

from machine.cycle import ProgramState
from tests.backend.test_start_counter import panel, press  # noqa: F401


@pytest.mark.parametrize("queue,inpos", [(3, True), (0, False), (1, False),
                                        (None, True), (0, None)])
def test_auto_drain_blocks_replacement_and_start(panel, queue, inpos):
    b, st, calls, pins, now = panel
    b._cmd.program_open = lambda path: calls.append(("open", path))
    press(panel, 0)
    st.task_mode = b._lc.MODE_AUTO
    st.interp_state = b._lc.INTERP_IDLE
    st.queue, st.inpos = queue, inpos
    request = press(panel, 1)
    assert b.snapshot.program_state is ProgramState.RUNNING
    assert not b.load_program("other.ngc").ok
    assert not b.run_program(request).ok
    assert not calls
    now[0] += 2
    assert b.poll().program_state is ProgramState.RUNNING
    assert not calls
    st.queue, st.inpos = 0, True
    assert b.poll().program_state is ProgramState.IDLE
    assert not b.run_program(request).ok
    assert "run" not in calls
    st.task_mode = b._lc.MODE_MANUAL
    b.poll()
    assert b.run_program(press(panel, 2)).ok
    assert calls.count("run") == 1


def test_queue_does_not_hide_pause(panel):
    b, st, calls, _, _ = panel
    st.task_mode = b._lc.MODE_AUTO
    st.queue, st.inpos, st.paused = 1, False, True
    assert b.poll().program_state is ProgramState.PAUSED
    assert not calls
