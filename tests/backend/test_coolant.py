"""Coolant under review D (docs/software-interface.md "Manual coolant").

Both pumps are manual. Flood and mist are not bound to any output, and no
pump is ever shown as running from a program request. The interpreter's
M7/M8 request is kept only to prompt the operator.
"""

import pytest

from machine.cycle import ProgramState
from machine.signals import BY_ID, OPTIONAL_STATUS, READ_ONLY_DIAGNOSTICS, Role
from tests.conftest import ready, run


def mdi(mock, clock, text):
    assert mock.mdi(text).ok, text
    return run(mock, clock, 0.05)


def test_o04_o05_i15_are_spare_with_no_software_role(mock, clock):
    ready(mock, clock)
    mdi(mock, clock, "M8")
    s = mock.snapshot
    for sid in ("O04", "O05", "I15"):
        assert BY_ID[sid].role is Role.SPARE and BY_ID[sid].name == "unassigned"
        assert s.diagnostics[sid].commanded is None          # never driven
        assert sid not in READ_ONLY_DIAGNOSTICS
    assert "I15" not in OPTIONAL_STATUS and "I15" not in s.statuses


def test_requests_follow_m7_m8_m9(mock, clock):
    ready(mock, clock)
    s = mdi(mock, clock, "M8")
    assert s.flood_requested and not s.mist_requested
    s = mdi(mock, clock, "M7")
    assert s.flood_requested and s.mist_requested
    s = mdi(mock, clock, "M9")
    assert not s.flood_requested and not s.mist_requested


def test_tool_change_keeps_the_request(mock, clock):
    ready(mock, clock)
    mdi(mock, clock, "M8")
    assert mock.change_tool(1).ok
    assert run(mock, clock, 0.05).flood_requested
    assert mock.confirm_tool_change(1).ok
    assert run(mock, clock, 0.05).flood_requested


@pytest.mark.parametrize("how", ["abort", "machine_off", "estop", "disconnect", "end"])
def test_request_clears_and_does_not_come_back(mock, clock, tmp_path, how):
    ready(mock, clock)
    if how == "end":
        p = tmp_path / "c.ngc"
        p.write_text("G20 G90\nM8\nG1 X0.2 F30\nM2\n")
        assert mock.load_program(str(p)).ok
        mock.panel_buttons(start=True)
        s = run(mock, clock, 0.1)
        assert mock.run_program(s.pending_start_request).ok
        mock.panel_buttons(start=False)
        assert run(mock, clock, 0.2).flood_requested
        assert run(mock, clock, 3.0).program_state is ProgramState.IDLE
    else:
        mdi(mock, clock, "M8")
        if how == "disconnect":
            mock.disconnect()
            run(mock, clock, 0.1)
            mock.reconnect()
        else:
            assert getattr(mock, how)().ok
    assert not run(mock, clock, 0.5).flood_requested
    if how == "estop":
        assert mock.estop_reset().ok
    if how in ("machine_off", "estop"):
        assert mock.machine_on().ok
    assert not run(mock, clock, 0.5).flood_requested
