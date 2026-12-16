"""The rough plot is independent of machine travel and of the live marker."""
import pytest

from gui.edit.edit_tab import EditTab
from gui.run.run_tab import RunTab
from gui.unit_state import UnitState


@pytest.mark.parametrize("program", [
    "G20 G90\nG0 X-1 Y0.5\nG1 Z-0.25 F10\nG91 X3\nM2\n",
    "G21 G90\nG0 X-25.4 Y12.7\nG1 Z-6.35 F254\nG91 X76.2\nM2\n",
])
def test_plotted_ranges(mock, qtbot, tmp_path, program):
    units = UnitState()
    edit = EditTab(mock, units)
    run = RunTab(mock, units)
    qtbot.addWidget(edit)
    qtbot.addWidget(run)
    path = tmp_path / "trial.ngc"
    path.write_text(program)
    assert edit.open_file(str(path))
    edit.build_preview()
    run._load_listing(str(path))
    for metric in (False, True, False):
        if units.is_metric != metric:
            units.toggle()
        for plot in (edit.preview, run.preview):
            assert "assumes work X0 Y0 Z0" in plot.origin_note.text()
            assert plot._segments[0][1][0] == (0, 0, 0)
            plot.set_tool((55, 66, 77))
            plot.plane.setCurrentIndex(2)
            for axis, lo, hi in (("X", -1, 2), ("Y", 0, .5), ("Z", -.25, 0)):
                assert f"{axis} {units.length(lo)} to {units.length(hi)}" in plot.ranges.text()
    edit.editor.insertPlainText("G999\n")
    units.toggle()
    assert not edit.preview.ranges.text()
    assert "Plotted" in run.preview.ranges.text()
    edit.build_preview()
    assert "unavailable" in edit.preview.ranges.text()
    run._load_listing("")
    assert not run.preview.ranges.text()
