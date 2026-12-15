"""Machining flood on O05 (review C, docs/software-interface.md coolant table).

M8 requests flood through O05, M9 clears it, M7 has no actuator. The mock
reports the request only: no flow feedback exists, so nothing claims flow.
"""

import pytest

from machine.cycle import ProgramState
from machine.signals import BY_ID, OPTIONAL_STATUS, Role
from tests.conftest import ready, run


def o05(mock):
    return mock.snapshot.diagnostics["O05"].commanded


def mdi(mock, clock, text):
    assert mock.mdi(text).ok, text
    return run(mock, clock, 0.05)


def test_startup_has_no_request_and_flow_is_never_claimed(mock, clock):
    ready(mock, clock)
    s = mock.snapshot
    assert not s.flood_requested and not s.mist_requested
    assert o05(mock) is False
    assert s.diagnostics["O05"].measured is None          # no flow feedback
    assert "not monitored" in s.diagnostics["O05"].units


def test_m8_twice_then_m9_twice_gives_one_edge_each(mock, clock):
    ready(mock, clock)
    mock.o05_transitions.clear()
    for cmd in ("M8", "M8", "M9", "M9"):
        mdi(mock, clock, cmd)
    assert mock.o05_transitions == [True, False]


def test_m7_alone_never_drives_o05(mock, clock):
    ready(mock, clock)
    mock.o05_transitions.clear()
    s = mdi(mock, clock, "M7")
    assert s.mist_requested and not s.flood_requested
    assert o05(mock) is False and mock.o05_transitions == []
    s = mdi(mock, clock, "M9")
    assert not s.mist_requested


def test_tool_change_keeps_flood_requested(mock, clock):
    ready(mock, clock)
    mdi(mock, clock, "M8")
    assert mock.change_tool(1).ok
    s = run(mock, clock, 0.05)
    assert s.tool_change_request == 1
    assert s.flood_requested and o05(mock) is True        # no implicit M9
    assert mock.confirm_tool_change(1).ok
    assert run(mock, clock, 0.05).flood_requested


@pytest.mark.parametrize("how", ["abort", "machine_off", "estop", "disconnect", "end"])
def test_flood_goes_off_and_does_not_come_back_by_itself(mock, clock, tmp_path, how):
    ready(mock, clock)
    if how == "end":
        p = tmp_path / "c.ngc"
        p.write_text("G20 G90\nM8\nG1 X0.2 F30\nM2\n")
        assert mock.load_program(str(p)).ok
        mock.panel_buttons(start=True)
        s = run(mock, clock, 0.1)
        assert mock.run_program(s.pending_start_request).ok
        mock.panel_buttons(start=False)
        run(mock, clock, 0.2)
        assert o05(mock) is True
        s = run(mock, clock, 3.0)
        assert s.program_state is ProgramState.IDLE
    else:
        mdi(mock, clock, "M8")
        assert o05(mock) is True
        if how == "disconnect":
            mock.disconnect()
            run(mock, clock, 0.1)
            mock.reconnect()
        else:
            assert getattr(mock, how)().ok
    s = run(mock, clock, 0.5)
    assert not s.flood_requested and o05(mock) is False
    if how in ("machine_off", "estop"):
        if how == "estop":
            assert mock.estop_reset().ok
        assert mock.machine_on().ok
    s = run(mock, clock, 0.5)
    assert not s.flood_requested and o05(mock) is False   # fresh M8 needed
    s = mdi(mock, clock, "M8")
    assert o05(mock) is True


def test_o04_and_i15_have_no_software_role(mock, clock):
    ready(mock, clock)
    mdi(mock, clock, "M8")
    s = mock.snapshot
    assert BY_ID["O04"].role is Role.SPARE and BY_ID["I15"].role is Role.SPARE
    assert "I15" not in OPTIONAL_STATUS and "I15" not in s.statuses
    assert s.diagnostics["O04"].commanded is None
