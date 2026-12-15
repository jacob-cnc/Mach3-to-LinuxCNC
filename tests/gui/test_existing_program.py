"""Attaching a display never adopts a controller file as an editor load."""
from dataclasses import replace

import pytest

from gui.main_window import MainWindow
from gui.start_gate import EditorStatus, validate_start
from machine.mock_backend import MockBackend


@pytest.mark.parametrize("units", ["G20", "G21"])
def test_existing_file_and_pending_request(qtbot, clock, tmp_path, units):
    path = tmp_path / "existing.ngc"
    path.write_bytes(f"{units}\nM2\n".encode())
    backend = MockBackend(clock=clock)
    backend.poll()
    assert backend.estop_reset().ok and backend.machine_on().ok and backend.home_all().ok
    clock.advance(2)
    backend.poll()
    assert backend.load_program(str(path)).ok
    backend._start_request = 7  # already present before the first display poll
    before = list(backend.command_log)
    win = MainWindow(backend, start_timer=False)
    qtbot.addWidget(win)
    win.tick()
    assert backend.snapshot.all_homed
    assert win.run.lbl_file.text() == path.name
    assert win.run.listing.toPlainText().startswith(units)
    assert win.gate.loaded is None and win.gate.passed is None
    assert backend.command_log == before

    backend._start_request += 1
    win.tick()
    label = win.manual.lbl_start_gate.text()
    assert "Start refused" in label and "this session" in label
    assert "G20/G21" not in label
    assert backend.command_log == before

    # A units flag alone cannot establish ownership of the controller file.
    ed = EditorStatus(units_declared=True, preview_current=True)
    assert "this session" in validate_start(backend.snapshot, ed)
    missing = replace(ed, loaded_path=str(path), units_declared=False)
    assert "G20/G21" in validate_start(backend.snapshot, missing)
