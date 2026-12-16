"""Run tab: follows the controller's loaded program and executing line."""

import os
import pytest

from gui.run.run_tab import PREVIEW_MAX_LINES, format_elapsed
from machine.cycle import ProgramState
from tests.gui.test_main_window import EXAMPLE, make_ready, step, win  # noqa: F401


def start_demo(win, clock):
    make_ready(win, clock)
    b = win.backend
    assert b.mdi("G0 X2 Y2 Z-1").ok
    step(win, clock, 8.0)
    for axis in range(3):
        assert b.touch_off(axis, 0.0).ok
    assert win.edit.open_file(EXAMPLE)
    assert win.edit.load_to_controller().ok
    step(win, clock, 0.05)
    b.panel_buttons(start=True)
    step(win, clock, 0.1)
    b.panel_buttons(start=False)
    step(win, clock, 0.1)
    assert b.snapshot.program_state is ProgramState.RUNNING


def test_shows_nothing_until_the_controller_has_a_program(win):
    run = win.run
    assert "No program loaded" in run.lbl_file.text()
    assert run.listing.toPlainText() == ""
    assert run.listing.isReadOnly()
    assert not run.btn_run_from.isEnabled()


def test_listing_and_preview_come_from_the_loaded_file(win, clock):
    make_ready(win, clock)
    assert win.edit.open_file(EXAMPLE)
    step(win, clock, 0.05)
    assert win.run.listing.toPlainText() == ""             # opened is not loaded
    assert win.edit.load_to_controller().ok
    step(win, clock, 0.05)
    with open(EXAMPLE) as f:
        assert win.run.listing.toPlainText() == f.read()
    assert win.run.lbl_file.text() == "demo_pocket_outline.ngc"
    assert win.run.preview._segments
    assert all(len(seg) == 3 for seg in win.run.preview._segments)
    assert win.run.lbl_units.text() == "G20"
    # Editing in the Edit tab does not change what the Run tab shows.
    win.edit.editor.appendPlainText("G0 X99")
    step(win, clock, 0.05)
    assert "X99" not in win.run.listing.toPlainText()


def test_tracks_the_executing_line_and_tool(win, clock):
    start_demo(win, clock)
    step(win, clock, 1.0)
    s = win.backend.snapshot
    assert s.program_line > 0
    run = win.run
    assert run._line == s.program_line
    assert run.listing.textCursor().blockNumber() == s.program_line - 1
    assert len(run.listing.extraSelections()) == 1
    assert run.lbl_line.text().startswith(f"{s.program_line} of ")
    assert run.preview._tool == pytest.approx(tuple(a.work_in for a in s.axes))
    assert run.chip_state.text() == "Running"
    assert run.lbl_elapsed.text() != "-"


def test_pause_and_single_block_states(win, clock):
    start_demo(win, clock)
    b = win.backend
    step(win, clock, 0.5)
    b.panel_buttons(pause=True)
    step(win, clock, 0.1)
    b.panel_buttons(pause=False)
    step(win, clock, 0.3)
    assert "Paused" in win.run.chip_state.text()
    win.run.btn_single.click()
    step(win, clock, 0.1)
    assert b.snapshot.single_block
    assert "Single block" in win.run.chip_state.text()
    assert win.manual.btn_single.isChecked()               # one source of truth


def test_abort_returns_to_idle_and_keeps_run_time(win, clock):
    start_demo(win, clock)
    step(win, clock, 2.0)
    win.run.btn_abort.click()
    step(win, clock, 0.3)
    assert win.backend.snapshot.program_state is ProgramState.IDLE
    assert win.run.chip_state.text() == "Idle"
    assert win.run._line is None
    assert win.run.listing.extraSelections() == []
    assert win.run.lbl_elapsed.text() != "-"                # last run time stays visible


def test_unreadable_loaded_file_is_reported(win, clock, tmp_path):
    p = tmp_path / "gone.ngc"
    p.write_text("G20\nG1 X1 F10\n")
    make_ready(win, clock)
    assert win.edit.open_file(str(p))
    assert win.edit.load_to_controller().ok
    os.chmod(win.gate.loaded.path, 0o644)                    # Windows: read-only
    os.unlink(win.gate.loaded.path)                          # the staged snapshot
    win.run._file = ""                                       # force a re-read
    step(win, clock, 0.05)
    assert "Cannot read" in win.run.preview.chip.text()


def test_large_program_lists_without_preview(win, clock, tmp_path):
    p = tmp_path / "big.ngc"
    p.write_text("G20\n" + "G1 X1 F10\n" * (PREVIEW_MAX_LINES + 1))
    make_ready(win, clock)
    assert win.edit.open_file(str(p))
    assert win.edit.load_to_controller().ok
    step(win, clock, 0.05)
    assert win.run.preview._segments == []
    assert "No preview" in win.run.preview.chip.text()


def test_format_elapsed():
    assert format_elapsed(0) == "0:00"
    assert format_elapsed(75) == "1:15"
    assert format_elapsed(3725) == "1:02:05"


def test_coolant_is_a_manual_prompt_never_pump_status(win, clock):
    make_ready(win, clock)
    step(win, clock, 0.05)
    lbl = win.run.lbl_coolant
    assert lbl.text() == "No request (pumps are manual)"
    assert win.backend.mdi("M8").ok
    step(win, clock, 0.05)
    assert lbl.text() == "Program asks for M8 flood: pumps are manual"
    assert win.backend.mdi("M7").ok
    step(win, clock, 0.05)
    assert lbl.text() == "Program asks for M8 flood + M7 mist: pumps are manual"
    for word in ("on", "running", "flowing"):
        assert f" {word}" not in lbl.text().lower().replace("pumps are manual", "")
    assert win.backend.mdi("M9").ok
    step(win, clock, 0.05)
    assert lbl.text() == "No request (pumps are manual)"


def test_copy_staged_revision_only_for_fresh_selection(win, clock, monkeypatch):
    import hashlib
    from dataclasses import replace
    from pathlib import Path
    from types import SimpleNamespace
    from machine.interface import Freshness

    copied = []
    monkeypatch.setattr("gui.run.run_tab.QApplication", SimpleNamespace(
        clipboard=lambda: SimpleNamespace(setText=copied.append)))
    make_ready(win, clock)
    run = win.run
    assert not run.btn_digest.isEnabled()
    assert win.edit.open_file(EXAMPLE)
    assert win.edit.load_to_controller().ok
    step(win, clock, 0.05)
    s = win.backend.snapshot
    expected = hashlib.sha256(Path(s.program_file).read_bytes()).hexdigest()
    run.btn_digest.click()
    assert copied == [expected]
    for other in (replace(s, freshness=Freshness.STALE), replace(s, connected=False),
                  replace(s, program_file="")):
        run.update_snapshot(other)
        assert not run.btn_digest.isEnabled()
        assert expected not in run.btn_digest.toolTip()
        run._copy_digest()
    assert copied == [expected]
