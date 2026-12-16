"""Run time requires an observed start and an uninterrupted status stream."""
from dataclasses import replace

import pytest

from machine.cycle import ProgramState
from machine.interface import Freshness
from tests.gui.test_main_window import win  # noqa: F401


@pytest.mark.parametrize("lost", [dict(connected=False), dict(freshness=Freshness.STALE)])
@pytest.mark.parametrize("resume", [False, True])
def test_unobserved_finish(win, lost, resume):
    tab = win.run
    idle = replace(win.backend.snapshot, program_state=ProgramState.IDLE)
    running = replace(idle, program_state=ProgramState.RUNNING)
    tab.update_snapshot(idle)
    tab.update_snapshot(replace(running, timestamp=10))
    tab.update_snapshot(replace(running, timestamp=13))
    assert tab.lbl_elapsed.text() == "0:03"
    tab.update_snapshot(replace(running, timestamp=14, **lost))
    assert tab.lbl_elapsed.text() == "--"
    if resume:
        tab.update_snapshot(replace(running, timestamp=100))
        assert tab.lbl_elapsed.text() == "--"
    tab.update_snapshot(replace(idle, timestamp=110))
    assert tab.lbl_elapsed.text() == "--"
    tab.update_snapshot(replace(idle, timestamp=111))
    assert tab.lbl_elapsed.text() == "--"
    tab.update_snapshot(replace(running, timestamp=120))
    tab.update_snapshot(replace(idle, timestamp=125))
    assert tab.lbl_elapsed.text() == "0:05"
