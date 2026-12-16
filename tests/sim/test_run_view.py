"""P8.3 controller read-ahead, separate file and controller units, and work overlay."""
from hashlib import sha256
import os
import tempfile

import pytest

from tests.sim.test_sim_integration import (
    OperatingMode, ProgramState, _cam_check, backend, ensure_on_and_homed, gets,
    linuxcnc, mdi_wait, ok, poll_for, press, sim,
)


@pytest.mark.skipif(os.getenv("MILL_SIM_RUN_VIEW") != "1", reason="isolated SIM only")
def test_run_view(backend, qapp, monkeypatch, tmp_path):
    from gui.program_gate import ProgramGate
    from gui.run.run_tab import RunTab
    from gui.unit_state import UnitState

    assert backend.mode is OperatingMode.SIM
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    ensure_on_and_homed(backend)
    mdi_wait(backend, "G20 G90 G49 G54")
    mdi_wait(backend, "G10 L2 P1 X1 Y2 Z-1")
    data = (b"G21 G17 G90 G94 G54\nG0 X0 Y0 Z0\n(feed along X)\n"
            b"G1 X25.4 F60\nG1 Y12.7 F120\nM2\n")
    gate = ProgramGate(backend)
    units = UnitState()
    tab = RunTab(backend, units, gate)
    try:
        name = "metric.ngc"
        s = _cam_check(backend, gate, name, data, {name: sha256(data).hexdigest()})
        tab.update_snapshot(s)
        print("Loaded", tab.lbl_units.text(), tab.lbl_controller_units.text())
        assert (tab.lbl_units.text(), tab.lbl_controller_units.text()) == ("G21", "G20")
        assert tab.listing.toPlainText().splitlines() == data.decode().splitlines()
        assert not tab.preview.incomplete
        ends = {line: pts[-1] for _, pts, line in tab.preview._segments}
        assert ends[4] == pytest.approx((1, 0, 0))
        assert ends[5] == pytest.approx((1, 0.5, 0))
        press("cycle-start", backend)
        s = backend.poll()
        gate.poll(s)
        assert gate.start_block_reason(s) == ""
        ok(backend.run_program(s.pending_start_request))
        gate.note_started()
        s = poll_for(backend, 20, lambda a: a.program_line == 4 and a.axes[0].work_in > .05)
        assert s.program_state is ProgramState.RUNNING and s.program_line == 4
        press("cycle-pause", backend)
        s = poll_for(backend, 5, lambda a: a.program_state is ProgramState.PAUSED)
        assert s.program_state is ProgramState.PAUSED
        s = poll_for(backend, 0.5)
        raw = linuxcnc.stat()
        raw.poll()
        gate.poll(s)
        tab.update_snapshot(s)
        print("Paused motion, interpreter, read", raw.motion_line, raw.current_line, raw.read_line,
              "display", tab.lbl_line.text(), tab.lbl_controller_units.text(), tab.lbl_ovr.text())
        assert raw.motion_line == s.program_line == tab.preview._hl_line == 4
        assert tab.listing.textCursor().blockNumber() == 3
        assert tab.listing.textCursor().block().text() == "G1 X25.4 F60"
        assert tab.lbl_line.text().startswith("4 of ")
        assert tab.lbl_controller_units.text() == s.program_units == "G21"
        assert tab.lbl_ovr.text() == " / ".join(
            f"{ch.applied * 100:.0f}%" for ch in (s.panel.feed, s.panel.spindle, s.panel.rapid))
        for _ in range(2):
            assert tab.preview._tool == pytest.approx(tuple(a.work_in for a in s.axes))
            assert tab.preview._hl_line == 4 and tab.lbl_controller_units.text() == "G21"
            units.toggle()
        press("cycle-start", backend)
        s = poll_for(backend, 90, lambda a: a.program_state is ProgramState.IDLE
                     and a.at_rest and gets("mode-is-manual") == "TRUE")
        assert s.program_state is ProgramState.IDLE and s.at_rest
        gate.poll(s)
        tab.update_snapshot(s)
        assert not tab.listing.extraSelections() and tab.preview._hl_line is None
        assert tab.preview._tool == pytest.approx(ends[5])
        assert tuple(a.machine_in for a in s.axes) == pytest.approx((2, 2.5, -1))
        print("Idle work", tab.preview._tool, "machine", tuple(a.machine_in for a in s.axes))
    finally:
        tab.close_review()
        tab.close()
