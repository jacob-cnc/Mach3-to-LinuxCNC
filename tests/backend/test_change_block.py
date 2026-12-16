"""Offline program changes must hold the rest of the block until confirmation."""
import pytest

from tests.backend.test_mock_backend import _start
from tests.conftest import ready, run


def begin(mock, clock, tmp_path, blocks):
    ready(mock, clock)
    p = tmp_path / "change.ngc"
    p.write_text("G20 G90\nS500 M3\n" + blocks + "\nG4 P2\nM2\n")
    assert mock.load_program(str(p)).ok
    _start(mock, clock)
    return run(mock, clock, .25)


@pytest.mark.parametrize("change", ["T1 M6", "M06T01", "T1\nM6"])
def test_defer_modal_changes(mock, clock, tmp_path, change):
    s = begin(mock, clock, tmp_path, change + " G43 H1 M8")
    assert s.tool_change_request == 1 and s.spindle_dir == 0
    assert s.offsets.tool_length_in == 0
    assert not s.flood_requested
    assert mock.confirm_tool_change(1).ok
    s = run(mock, clock, .2)
    assert s.offsets.tool_length_in == pytest.approx(1)
    assert s.flood_requested and s.spindle_dir == 0


def test_confirmed_block_keeps_remaining_words(mock, clock, tmp_path):
    s = begin(mock, clock, tmp_path, "T1 M6 S800 M3 G0 X0.1")
    assert s.spindle_dir == 0 and s.axes[0].machine_in == 0
    assert mock.confirm_tool_change(1).ok
    s = run(mock, clock, .5)
    assert s.spindle_dir == 1
    assert s.axes[0].machine_in == pytest.approx(.1)


def test_reselect_current_tool_stops_prior_spindle(mock, clock, tmp_path):
    begin(mock, clock, tmp_path, "T1 M6\nM3\nT1 M6")
    assert mock.confirm_tool_change(1).ok
    s = run(mock, clock, .2)
    assert s.tool_change_request is None
    assert s.spindle_dir == 0


def test_abort_cancels_remainder(mock, clock, tmp_path):
    begin(mock, clock, tmp_path, "T1 M6 G43 H1 M7")
    assert mock.abort().ok
    assert not mock.confirm_tool_change(1).ok
    s = run(mock, clock, .5)
    assert s.tool == 0 and s.offsets.tool_length_in == 0
    assert not s.mist_requested and s.spindle_dir == 0
