"""Run tab: guided run-from-line, end to end against the offline mock."""

import tempfile

import pytest

from machine.cycle import ProgramState
from tests.gui.test_main_window import EXAMPLE, make_ready, step, win  # noqa: F401

PROGRAM = """(resume test program)
G20 G17 G90 G94
G54
T1 M6
G43 H1
S12000 M3
G0 Z0.25
G0 X0.25 Y0
G1 Z-0.05 F10
G1 X1.75 F20
G1 Y1.0
G1 X0.25
G0 Z0.25
M5
M2
"""


@pytest.fixture
def prog(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    p = tmp_path / "part.ngc"
    p.write_text(PROGRAM)
    return str(p)


def press_start(win, clock):
    b = win.backend
    b.panel_buttons(start=True)
    step(win, clock, 0.1)
    b.panel_buttons(start=False)
    step(win, clock, 0.1)


def run_to_end(win, clock, limit_s=60.0):
    b = win.backend
    t = 0.0
    while b.snapshot.program_state is not ProgramState.IDLE and t < limit_s:
        if b.snapshot.tool_change_request is not None:
            assert b.confirm_tool_change(b.snapshot.tool_change_request).ok
        step(win, clock, 0.5)
        t += 0.5
    assert b.snapshot.program_state is ProgramState.IDLE


def no_faults(b):
    stopped = [m for m in b.log if "Program stopped" in m or "not simulated" in m]
    assert not stopped, stopped


def ready_with_program(win, clock, path):
    b = win.backend
    b.log = []
    msg = b._msg
    b._msg = lambda text: (b.log.append(text), msg(text))
    make_ready(win, clock)
    assert b.change_tool(1).ok                     # T1 in, its length applied
    step(win, clock, 0.05)
    assert b.confirm_tool_change(b.snapshot.tool_change_request).ok
    assert b.mdi("G0 X2 Y2 Z-2").ok
    step(win, clock, 8.0)
    for axis in range(3):                          # work zero touched with T1
        assert b.touch_off(axis, 0.0).ok
    assert b.mdi("G0 Z1").ok
    step(win, clock, 4.0)
    assert win.edit.open_file(path)
    assert win.edit.load_to_controller().ok
    step(win, clock, 0.05)


def test_listing_click_picks_the_resume_line(win, clock, prog):
    ready_with_program(win, clock, prog)
    run = win.run
    cur = run.listing.textCursor()
    cur.movePosition(cur.Start)
    cur.movePosition(cur.Down, n=10)
    run.listing.setTextCursor(cur)
    assert run.spin_line.value() == 11


def test_refusal_is_shown_and_nothing_is_loaded(win, clock):
    make_ready(win, clock)
    assert win.edit.open_file(EXAMPLE)          # demo program selects no tool
    assert win.edit.load_to_controller().ok
    step(win, clock, 0.05)
    win.run.confirm = lambda plan: pytest.fail("refused plans are never shown")
    win.run.spin_line.setValue(10)
    assert win.run.request_resume() is None
    assert "Cannot resume" in win.run.chip_resume.text()
    assert win.run.resume is None
    assert win.backend.snapshot.program_file == win.gate.loaded.path
    assert win.gate.loaded.name == "demo_pocket_outline.ngc"


def test_declined_confirmation_arms_nothing(win, clock, prog):
    ready_with_program(win, clock, prog)
    win.run.confirm = lambda plan: False
    win.run.spin_line.setValue(11)
    assert win.run.request_resume() is None
    assert win.run.resume is None
    assert win.gate.loaded.name == "part.ngc"
    assert win.backend.snapshot.program_file == win.gate.loaded.path


def test_armed_resume_shows_source_and_cancel_reloads(win, clock, prog):
    ready_with_program(win, clock, prog)
    run = win.run
    run.confirm = lambda plan: True
    run.spin_line.setValue(11)
    plan = run.request_resume()
    assert plan is not None and plan.line == 11
    step(win, clock, 0.05)
    s = win.backend.snapshot
    assert s.program_file == win.gate.loaded.path
    assert win.gate.loaded.name == "part-resume-L11.ngc"
    assert "resume" in run.btn_digest.text()
    assert win.gate.loaded.digest in run.btn_digest.toolTip()
    assert win.gate.loaded.restart_preamble_lines == len(plan.preamble)
    assert run.lbl_file.text() == "part.ngc"
    assert run.listing.toPlainText() == PROGRAM.rstrip("\n") or \
        run.listing.toPlainText() == PROGRAM
    assert "armed" in run.chip_resume.text()
    assert run._line == 11                        # the pick-up line is highlighted
    assert run.lbl_line.text().startswith("11 of ")
    assert not run.btn_run_from.isEnabled()
    assert run.btn_cancel_resume.isEnabled()
    run.cancel_resume()
    step(win, clock, 0.05)
    assert win.gate.loaded.name == "part.ngc"
    assert win.backend.snapshot.program_file == win.gate.loaded.path
    assert run.resume is None


def test_loading_another_program_disarms(win, clock, prog):
    ready_with_program(win, clock, prog)
    win.run.confirm = lambda plan: True
    win.run.spin_line.setValue(11)
    assert win.run.request_resume()
    step(win, clock, 0.05)
    assert win.edit.load_to_controller().ok      # the editor still has the source
    step(win, clock, 0.05)
    assert win.run.resume is None
    assert win.run.btn_run_from.isEnabled()


def test_resume_runs_through_tool_change_and_ends_like_the_full_run(win, clock, prog):
    ready_with_program(win, clock, prog)
    b = win.backend
    press_start(win, clock)                       # full run first
    run_to_end(win, clock)
    full_end = tuple(a.machine_in for a in b.snapshot.axes)

    # An empty spindle (T0, no length) so the resume must change the tool.
    b._tool, b._tlo = 0, 0.0
    b._recompute_offset()
    assert win.run.chip_resume.text() == ""
    assert b.mdi("G0 X3 Y3").ok
    step(win, clock, 4.0)

    run = win.run
    run.confirm = lambda plan: True
    run.spin_line.setValue(11)                    # G1 Y1.0
    assert run.request_resume()
    step(win, clock, 0.05)
    press_start(win, clock)
    # The preamble's M6 holds the program for the operator.
    t = 0.0
    while b.snapshot.tool_change_request is None and t < 20:
        step(win, clock, 0.2)
        t += 0.2
    assert b.snapshot.tool_change_request == 1
    assert b.snapshot.program_state is ProgramState.RUNNING
    assert b.snapshot.spindle_dir == 0
    assert run.listing.toPlainText().startswith("(resume test program)")
    assert b.confirm_tool_change(b.snapshot.tool_change_request).ok
    seen_lines = set()
    t = 0.0
    while b.snapshot.program_state is not ProgramState.IDLE and t < 60:
        step(win, clock, 0.2)
        t += 0.2
        if run._line:
            seen_lines.add(run._line)
    assert b.snapshot.program_state is ProgramState.IDLE
    no_faults(b)
    assert {11, 12, 13} <= seen_lines <= set(range(9, 16))   # shown as source lines
    end = tuple(a.machine_in for a in b.snapshot.axes)
    assert end == pytest.approx(full_end, abs=1e-6)
    assert b.snapshot.tool == 1
    assert b.snapshot.offsets.tool_length_in == pytest.approx(1.0)
    assert "finished" in run.chip_resume.text()


PATTERN = """(pattern subroutine, CAM Q8)
G20 G17 G90 G94
G54
T1 M6
G43 H1
S12000 M3
G0 Z0.25
G0 X0 Y0 F20
o100 sub
G0 Z0.25
X[#1+0.25] Y[#2+0.25]
G1 Z-0.05
G1 X[#1+0.75]
G0 Z0.25
o100 endsub
o100 call [0] [0]
o100 call [1] [0]
o100 call [1] [0.5]
M5
M2
"""


def test_pattern_resume_at_a_call_ends_like_the_full_run(win, clock, tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    p = tmp_path / "pattern.ngc"
    p.write_text(PATTERN)
    ready_with_program(win, clock, str(p))
    b = win.backend
    assert win.gate.loaded.name == "pattern.ngc"
    press_start(win, clock)
    run_to_end(win, clock)
    no_faults(b)
    full_end = tuple(a.machine_in for a in b.snapshot.axes)
    run = win.run
    run.confirm = lambda plan: True
    run.spin_line.setValue(12)                    # inside the subroutine: refused
    assert run.request_resume() is None and "inside pattern subroutine" in \
        run.chip_resume.text()
    run.spin_line.setValue(17)                    # the second copy
    plan = run.request_resume()
    assert plan is not None and plan.defs
    step(win, clock, 0.05)
    assert win.gate.loaded.restart_preamble_lines == plan.header_lines
    press_start(win, clock)
    seen = set()
    t = 0.0
    while b.snapshot.program_state is not ProgramState.IDLE and t < 60:
        step(win, clock, 0.2)
        t += 0.2
        if run._line:
            seen.add(run._line)
    no_faults(b)
    assert seen and seen <= set(range(10, 21))    # source lines, never the copy's
    assert tuple(a.machine_in for a in b.snapshot.axes) == pytest.approx(full_end, abs=1e-6)
