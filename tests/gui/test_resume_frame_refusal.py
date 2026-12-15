"""A stale Z must be refused before confirmation or staging."""
from pathlib import Path

import pytest

from tests.gui.test_run_resume import PROGRAM, prog, ready_with_program, win  # noqa: F401


def test_cancelled_length_needs_new_z(win, clock, prog):
    source = PROGRAM.replace("G1 Y1.0", "G49\nG1 Y1.0")
    Path(prog).write_text(source)
    ready_with_program(win, clock, prog)
    original = win.gate.loaded
    history = list(win.backend.command_log)
    win.run.confirm = lambda plan: pytest.fail("unresolved position reached confirmation")
    win.run.spin_line.setValue(source.splitlines().index("G1 Y1.0") + 1)
    assert win.run.request_resume() is None
    assert "Z not set" in win.run.chip_resume.text()
    assert win.gate.loaded is original
    assert win.backend.command_log == history
