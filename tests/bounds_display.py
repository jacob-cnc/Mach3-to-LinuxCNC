"""Compare the checked CAM file with the Run display without pressing Start."""
from gui.run.run_tab import RunTab
from gui.unit_state import UnitState


def check_bounds(backend, gate, snap):
    units = UnitState()
    tab = RunTab(backend, units, gate)
    ext = gate.outcome.check.extents
    try:
        tab.update_snapshot(snap)
        for suffix, scale, digits in (("in", 1, 4), ("mm", 25.4, 3)):
            hint = tab.chip_gate.toolTip()
            assert f"({suffix}), snapshot {gate.loaded.digest[:8]}" in hint, hint
            for i, axis in enumerate("XYZ"):
                lo, hi = ext.lo[i], ext.hi[i]
                a, b = ext.lines[i]
                assert a >= 0 and b >= 0 and lo <= hi
                for line, position in ((a, lo), (b, hi)):
                    if line == 0:
                        assert abs(position - snap.axes[i].machine_in) <= 0.00005
                start = "start pose" if a == 0 else f"L{a}"
                end = "start pose" if b == 0 else f"L{b}"
                low = f"{lo * scale:+.{digits}f}"
                high = f"{hi * scale:+.{digits}f}"
                expected = f"{axis}  {low} ({start}) to {high} ({end})"
                assert expected in hint.splitlines(), (expected, hint)
                print("Checked bounds", gate.loaded.digest[:8], suffix, expected)
            units.toggle()
        assert tab.chip_gate.toolTip() != hint
    finally:
        tab.close_review()
        tab.close()
