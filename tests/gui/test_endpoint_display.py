"""Offline coverage of the opt-in SIM endpoint renderer."""
from dataclasses import replace

import pytest

from machine.interface import AxisState, Freshness, MachineSnapshot, OperatingMode
from machine.cycle import ProgramState
from tests.endpoint_display import check_display


@pytest.mark.parametrize("code", ["G20", "G21"])
@pytest.mark.parametrize("state,feed", [
    (ProgramState.IDLE, 0.0), (ProgramState.PAUSED, 0.0), (ProgramState.RUNNING, 12.375),
])
def test_endpoint_display(qapp, code, state, feed):
    axes = tuple(AxisState(machine_in=x, work_in=x - 0.125, homed=True)
                 for x in (1.0, 0.5, -0.5))
    snap = MachineSnapshot(OperatingMode.SIM, connected=True, freshness=Freshness.FRESH,
                           axes=axes, program_units=code, program_state=state,
                           current_feed_in_min=feed)
    check_display(snap)
    with pytest.raises(AssertionError):
        check_display(replace(snap, freshness=Freshness.STALE))
    with pytest.raises(AssertionError):
        check_display(replace(snap, connected=False))
