"""P8.6 external source edits during a real mock cycle, without injected states."""
from pathlib import Path

import pytest

from machine.cycle import ProgramState
from tests.gui.test_main_window import step, win  # noqa: F401
from tests.gui.test_run_resume import (
    PROGRAM, no_faults, press_start, prog, ready_with_program, run_to_end,
)


@pytest.mark.parametrize("state", [ProgramState.RUNNING, ProgramState.PAUSED,
                                   ProgramState.STEP_WAIT])
def test_external_revision_during_cycle(win, clock, prog, state):
    ready_with_program(win, clock, prog)
    b, ed = win.backend, win.edit
    first = win.gate.loaded
    staged = Path(first.path)
    original = Path(prog).read_bytes()
    messages = []
    ed.message.connect(lambda text, level: messages.append(text))

    def loads():
        return sum(r.command == "load_program" for _, r, _ in b.command_log)

    def until(predicate):
        for _ in range(200):
            clock.advance(.1)
            win.tick()
            if predicate():
                return
        pytest.fail(str((b.snapshot.program_state, b.snapshot.program_line)))

    press_start(win, clock)
    until(lambda: b.snapshot.program_line == 10)
    if state is ProgramState.PAUSED:
        b.panel_buttons(pause=True)
        step(win, clock, .1)
        b.panel_buttons(pause=False)
        step(win, clock, .3)
    elif state is ProgramState.STEP_WAIT:
        win.run.btn_single.click()
        until(lambda: b.snapshot.program_state is state)
    assert b.snapshot.program_state is state
    win.tabs.setCurrentWidget(ed)
    revision = PROGRAM.replace("G1 Y1.0", "G1 Y0.5").encode()
    Path(prog).write_bytes(revision)
    ed.editor.insertPlainText("(local draft)\n")
    assert not ed.save()
    assert "Source changed" in messages[-1]
    assert Path(prog).read_bytes() == revision
    draft = Path(prog).with_name("draft.ngc")
    assert ed.save_to(str(draft))
    assert "(local draft)" in draft.read_text()
    ed.build_preview()
    assert ed.preview_current()
    assert not ed.buttons["load"].isEnabled()
    assert ed.load_to_controller() is None
    assert loads() == 1
    assert staged.read_bytes() == original
    assert win.gate.loaded == first
    assert b.snapshot.program_file == first.path
    if state is ProgramState.STEP_WAIT:
        win.run.btn_single.click()
        step(win, clock, .1)
    if state is not ProgramState.RUNNING:
        press_start(win, clock)
    run_to_end(win, clock)
    no_faults(b)
    assert b.snapshot.axes[1].work_in == pytest.approx(1.)
    assert loads() == 1
    assert ed.open_file(prog)
    Path(prog).write_bytes(revision + b"(updated again)\n")
    assert ed.load_to_controller() is None
    assert "differs" in messages[-1]
    ed.reload()
    assert loads() == 1
    assert "updated again" in ed.text()
    assert ed.load_to_controller().ok
    step(win, clock, .1)
    assert loads() == 2
    assert Path(b.snapshot.program_file).read_bytes() == Path(prog).read_bytes()
    assert staged.read_bytes() == original
    press_start(win, clock)
    run_to_end(win, clock)
    no_faults(b)
    assert b.snapshot.axes[1].work_in == pytest.approx(.5)
