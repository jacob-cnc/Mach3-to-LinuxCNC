from dataclasses import replace
from types import SimpleNamespace

from gui.run.run_tab import RunTab
from gui.unit_state import UnitState
from machine.program_check import Extents


def test_checked_bounds(qtbot, mock, monkeypatch, tmp_path):
    units = UnitState()
    tab = RunTab(mock, units)
    qtbot.addWidget(tab)
    path = tmp_path / "bounds.ngc"
    path.write_bytes(b"G20\nM2\n")
    snap = replace(mock.snapshot, program_file=str(path))
    tab.update_snapshot(snap)
    original = tab.chip_gate.toolTip()
    ext = Extents()
    ext.add([-1, 0, 0], 4, (True, False, True))
    ext.add([2, 0, 1], 9, (True, False, True))
    tab.gate.loaded = SimpleNamespace(path=str(path), digest="123456789")
    tab.gate.outcome = SimpleNamespace(passed=True, check=SimpleNamespace(extents=ext))
    monkeypatch.setattr(tab.gate, "status", lambda s: ("passed", "ok"))
    tab.gate.outcome.check.start_machine = (3.0, 2.0, -1.0)
    tab.gate.outcome.check.first_moves = [(18, "STRAIGHT_TRAVERSE", (3., 2., -0.5))]
    tab._refresh_bounds("ok")
    assert "Start  X+3.0000  Y+2.0000  Z-1.0000" in tab.chip_gate.toolTip()
    assert units.length(-1) + " (L4)" in tab.chip_gate.toolTip()
    assert "Y  no measured range" in tab.chip_gate.toolTip()
    units.toggle()
    assert "+50.800 (L9)" in tab.chip_gate.toolTip()
    assert "L18 rapid  X+76.200  Y+50.800  Z-12.700" in tab.chip_gate.toolTip()
    ext.add([-3, 0, 2], 0, (True, False, True))
    tab._refresh_bounds("ok")
    hint = tab.chip_gate.toolTip()
    assert "-76.200 (start pose) to +50.800 (L9)" in hint
    assert "+50.800 (start pose)" in hint and "L0" not in hint
    tab._refresh_bounds("warn")
    assert tab.chip_gate.toolTip() == original
    for bad in (replace(snap, connected=False), replace(snap, program_file="other")):
        tab._snap = bad
        tab._refresh_bounds("ok")
        assert tab.chip_gate.toolTip() == original
