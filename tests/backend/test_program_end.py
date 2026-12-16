import pytest

from machine.cycle import ProgramState
from machine.gcode_sim import read_program
from machine.interface import ToolEntry
from machine.resume import ResumeError, plan_resume
from tests.conftest import ready, run


@pytest.mark.parametrize("end", ["M2", "m30"])
def test_motion_on_final_block(mock, clock, tmp_path, end):
    text = f"G20 G90\nM8\nG1 X0.2 F30 {end}\nG1 X0.8\n"
    ready(mock, clock)
    p = tmp_path / "final.ngc"
    p.write_text(text)
    assert mock.load_program(str(p)).ok
    mock.panel_buttons(start=True)
    request = run(mock, clock, 0.1).pending_start_request
    assert mock.run_program(request).ok
    mock.panel_buttons(start=False)
    assert run(mock, clock, 0.2).flood_requested
    s = run(mock, clock, 2)
    assert s.program_state is ProgramState.IDLE
    assert s.axes[0].work_in == pytest.approx(0.2)
    assert not s.flood_requested


def test_preview_and_resume_stop_at_program_end():
    text = "G20 G90 (M30)\nG0 X0 Y0 Z0.1\nG1 X0.1 F10 ; M2\nN40 G1 X0.2 M02\nG1 X0.8\n"
    tools = {1: ToolEntry(1, 1, .125)}
    assert plan_resume(text, 4, tools, current_tool=1)
    with pytest.raises(ResumeError, match="program end"):
        plan_resume(text, 5, tools, current_tool=1)
    blocks = read_program(text)
    assert [b.line for b in blocks] == [1, 2, 3, 4]
    assert blocks[-1].moves[-1].end[0] == pytest.approx(.2)

def test_single_block_needs_no_extra_start_for_final_move(mock, clock, tmp_path):
    ready(mock, clock)
    path = tmp_path / "single.ngc"
    path.write_text("G20 G90 G1 X0.2 F30 M30\nG1 X0.8\n")
    assert mock.load_program(str(path)).ok
    assert mock.set_single_block(True).ok
    mock.panel_buttons(start=True)
    assert mock.run_program(run(mock, clock, 0.1).pending_start_request).ok
    mock.panel_buttons(start=False)
    s = run(mock, clock, 2)
    assert s.program_state is ProgramState.IDLE
    assert s.axes[0].work_in == pytest.approx(0.2)
