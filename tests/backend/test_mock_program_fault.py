"""Offline program faults must retire simulated commands and preserve the reason."""
import pytest

from machine.cycle import ProgramState
from tests.backend.test_mock_backend import _start
from tests.conftest import ready, run


@pytest.mark.parametrize("block, reason", [
    ("G1 X0.1 F0", "feed move with F0"),
    ("G0 X999", "beyond soft limit"),
    ("T999 M6", "not in the tool table"),
])
def test_program_fault(mock, clock, tmp_path, block, reason):
    ready(mock, clock)
    p = tmp_path / "fault.ngc"
    p.write_text(f"G20 G90\nS500 M3 M8\nG4 P0.5\n{block}\nS900 M3\nM2\n")
    assert mock.load_program(str(p)).ok
    _start(mock, clock)
    s = run(mock, clock, .2)
    assert s.spindle_dir and s.flood_requested
    messages = []
    for _ in range(60):
        s = run(mock, clock, .02)
        messages.extend(s.messages)
    assert any(reason in m for m in messages), messages
    assert s.program_state is ProgramState.IDLE
    assert s.spindle_dir == s.spindle_rpm_cmd == 0
    assert not s.flood_requested and not s.mist_requested
    assert not any(a.moving for a in s.axes)
    assert s.tool_change_request is None
