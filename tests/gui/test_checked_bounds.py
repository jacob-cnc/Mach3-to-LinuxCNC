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
    tab._refresh_bounds("ok")
    assert units.length(-1) + " (L4)" in tab.chip_gate.toolTip()
    assert "Y  no measured range" in tab.chip_gate.toolTip()
    units.toggle()
    assert "+50.800 (L9)" in tab.chip_gate.toolTip()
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


def test_cam_bounds_display(qtbot, mock, monkeypatch, tmp_path):
    from gui.program_gate import Loaded, ProgramGate
    from tests.bounds_display import check_bounds

    gate = ProgramGate(mock)
    path = tmp_path / "plate.ngc"
    path.write_bytes(b"G20\nG0 Z1\nG1 X1 Y2 Z-1 F2\nM2\n")
    snap = replace(mock.snapshot, program_file=str(path))
    ext = Extents()
    ext.add([0, 0, 1], 2)
    ext.add([1, 2, -1], 3)
    gate.loaded = Loaded(str(path), "123456789", path.name, path.read_text(), 1)
    gate.outcome = SimpleNamespace(passed=True, check=SimpleNamespace(extents=ext))
    monkeypatch.setattr(gate, "status", lambda s: ("passed", "ok"))
    check_bounds(mock, gate, snap)
