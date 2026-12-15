"""The visible source and its exact saved bytes must match the explicit load."""
from pathlib import Path

import pytest

from tests.gui.test_editor_revision import PROGRAM, load
from tests.gui.test_main_window import step
from tests.gui.test_program_gate import checker, finish, sim, staged, win  # noqa: F401


@pytest.mark.parametrize("action", ["reload", "copy", "save_as", "other_folder"])
def test_same_text_is_not_a_new_load(sim, staged, checker, clock, action):
    load(sim, clock, staged)
    editor = sim.edit
    editor.start_check()
    finish(sim, clock)
    assert not sim.gate.start_block_reason(sim.backend.snapshot)
    loaded = sim.gate.loaded
    before = list(sim.backend.command_log)
    original = Path(editor.path)
    target = staged / "copy.ngc"
    if action == "reload":
        original.write_bytes(PROGRAM.replace(b"\n", b"\r\n"))
        editor.reload()
    elif action == "save_as":
        assert editor.save_to(str(target))
    else:
        if action == "other_folder":
            (staged / "other").mkdir()
            target = staged / "other" / original.name
        target.write_bytes(PROGRAM)
        assert editor.open_file(str(target))
    step(sim, clock, 0.04)
    assert editor.text() == PROGRAM.decode()
    assert not editor.editor_is_loaded()
    assert editor.editor_status().dirty
    assert "load required" in editor.chip_loaded.text()
    assert sim.gate.start_block_reason(sim.backend.snapshot)
    assert sim.gate.loaded is loaded
    assert Path(loaded.path).read_bytes() == PROGRAM
    assert list(sim.backend.command_log) == before
    assert editor.load_to_controller().ok
    step(sim, clock, 0.04)
    assert not editor.editor_status().dirty
    assert editor.editor_is_loaded()
    assert sim.gate.start_block_reason(sim.backend.snapshot)
    editor.start_check()
    finish(sim, clock)
    assert checker.calls[-1] == Path(editor.path).read_bytes().decode()
    assert not sim.gate.start_block_reason(sim.backend.snapshot)


def test_same_source_unchanged_bytes_stays_selected(sim, staged, checker, clock):
    load(sim, clock, staged)
    editor = sim.edit
    editor.reload()
    assert not editor.editor_status().dirty
    assert editor.editor_is_loaded()
    assert Path(sim.gate.loaded.path).read_bytes() == PROGRAM
