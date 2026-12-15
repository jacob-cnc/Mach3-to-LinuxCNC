"""Editor approval boundaries with an offline fake interpreter."""
from pathlib import Path
import threading

import pytest

from tests.gui.test_main_window import make_ready, step
from tests.gui.test_program_gate import checker, finish, sim, staged, win  # noqa: F401

PROGRAM = b"G20 G17 G90 G94 G54\nG0 X1 Y1\nM2\n"


def load(win, clock, folder, data=PROGRAM):
    make_ready(win, clock)
    path = folder / "part.ngc"
    path.write_bytes(data)
    assert win.edit.open_file(str(path))
    assert win.edit.load_to_controller().ok
    step(win, clock, 0.04)
    assert Path(win.gate.loaded.path).read_bytes() == data


@pytest.mark.parametrize("pending", [False, True])
def test_undo_cannot_restore_approval(sim, clock, checker, staged, pending):
    load(sim, clock, staged)
    ed, gate = sim.edit, sim.gate
    ed.build_preview()
    assert ed.preview_current()
    if pending:
        checker.hold = threading.Event()
    try:
        ed.start_check()
        future = gate._pending[2]
        if not pending:
            finish(sim, clock)
            assert not gate.start_block_reason(sim.backend.snapshot)
        ed.editor.insertPlainText("(revision)\n")
        ed.editor.undo()
    finally:
        if pending:
            checker.hold.set()
    future.result(5)
    finish(sim, clock)
    assert ed.text() == PROGRAM.decode()
    assert gate.start_block_reason(sim.backend.snapshot)
    assert not ed.check_current()
    assert not ed.preview_current()
    ed.start_check()
    finish(sim, clock)
    assert not gate.start_block_reason(sim.backend.snapshot)


def test_saved_crlf_uses_loaded_snapshot(sim, clock, checker, staged):
    data = PROGRAM.replace(b"\n", b"\r\n")
    load(sim, clock, staged, data)
    assert sim.edit.editor_is_loaded()
    sim.edit.start_check()
    finish(sim, clock)
    assert checker.calls == [data.decode()]
    assert Path(sim.gate.loaded.path).read_bytes() == data
    assert not sim.gate.start_block_reason(sim.backend.snapshot)


def test_editor_only_completion_discarded_after_undo(sim, clock, checker, staged):
    load(sim, clock, staged)
    ed = sim.edit
    ed.checker = checker
    ed.editor.insertPlainText("(draft)\n")
    checker.hold = threading.Event()
    try:
        ed.start_check()
        future = ed._check_future
        ed.editor.insertPlainText("(second edit)\n")
        ed.editor.undo()
    finally:
        checker.hold.set()
    future.result(5)
    ed._collect_check()
    assert not ed.check_current()
    assert ed.last_check is None
    assert sim.gate.start_block_reason(sim.backend.snapshot)
