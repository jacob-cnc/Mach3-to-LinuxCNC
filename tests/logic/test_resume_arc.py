"""Guided restart after an arc must not generate a bare G2/G3 block."""
import pytest

from machine.gcode_sim import read_program
from machine.program_subset import scan
from machine.resume import plan_resume
from tests.logic.test_resume import TOOLS


@pytest.mark.parametrize("arc", ["G2", "G3"])
@pytest.mark.parametrize("units", ["G20", "G21"])
@pytest.mark.parametrize("tail,expected", [
    ("I-1", "{arc} I-1"),
    ("G1 X3", "G1 X3"),
    ("G80\nG0 X2", "G80\nG0 X2"),
    ("F5\n(comment G1)\nN80 X0 Y1 I-1", "F5\n(comment G1)\nN80 {arc} X0 Y1 I-1"),
    ("N50 (X9 G1) j1 ; I2", "N50 (X9 G1) {arc} j1 ; I2"),
    ("G3 I-1", "G3 I-1"),
    ("M5", "M5"),
])
def test_resume_after_arc(arc, units, tail, expected):
    source = (f"{units} G17 G90 G91.1 G94 G54\nT1 M6\nG0 X2 Y1 Z-1\n"
              f"{arc} X2 Y1 I-1 F10\n{tail}\nM2")
    assert scan(source).ok
    plan = plan_resume(source, 5, TOOLS, current_tool=1)
    result = scan(plan.text, tools={1}, restart_preamble_lines=len(plan.preamble), spindle_tool=1)
    assert result.ok, result.reason
    assert not set(plan.preamble) & {"G2", "G3"}
    assert plan.body == tuple((expected.format(arc=arc) + "\nM2").splitlines())
    for i in range(len(plan.body)):
        assert plan.source_line(len(plan.preamble) + i + 1) == 5 + i



@pytest.mark.parametrize("arc", ["G2", "G3"])
@pytest.mark.parametrize("units", ["G20", "G21"])
def test_inherited_arc_geometry(arc, units):
    source = (f"{units} G17 G90 G91.1 G94 G54\nT1 M6\nG0 X2 Y1 Z-1\n"
              f"{arc} X0 Y1 I-1 F10\nF5\nN60 X2 Y1 I1\nG1 X3\nM2")
    plan = plan_resume(source, 5, TOOLS, current_tool=1)
    original = read_program(source)[4:]
    replay = read_program(plan.text)[len(plan.preamble):]
    for before, after in zip(original, replay, strict=True):
        assert before.moves == after.moves
    assert f"Restore inherited {arc} on source line 6." in plan.summary


@pytest.mark.parametrize("units", ["G20", "G21"])
def test_resume_preserves_source_precision(units):
    source = (f"{units} G17 G90 G91.1 G94 G54\nT1 M6\nG0 X1.123456 Y0.000001 Z-0.123456\n"
              "G3 I-1 F3.93701\nG1 X2\nM2")
    plan = plan_resume(source, 5, TOOLS, current_tool=1)
    assert "G0 X1.123456 Y0.000001" in plan.preamble
    assert "G1 Z-0.123456 F3.93701" in plan.preamble
    assert read_program(plan.text)[len(plan.preamble)].moves == read_program(source)[4].moves


@pytest.mark.parametrize("arc", ["G2", "G3"])
@pytest.mark.parametrize("units", ["G20", "G21"])
@pytest.mark.parametrize("last", ["M02 X2 Y1 I1", "X2 Y1 I1 M30", "I1 M2"])
def test_terminal_arc_motion_precedes_stop(arc, units, last):
    source = (f"{units} G17 G90 G91.1 G94 G54\nT1 M6\nG0 X2 Y1 Z-1\n"
              f"{arc} X0 Y1 I-1 F10\nF5\nN60 {last}")
    assert scan(source).ok
    plan = plan_resume(source, 5, TOOLS, current_tool=1)
    assert plan.source_line(len(plan.preamble) + 2) == 6
    assert read_program(plan.text)[-1].moves == read_program(source)[-1].moves
    assert scan(plan.text, tools={1}, restart_preamble_lines=len(plan.preamble), spindle_tool=1).ok


def test_stop_without_motion_ends_arc_search():
    source = "G20 G17 G90 G91.1 G94 G54\nT1 M6\nG0 X2 Y1 Z-1\nG2 X0 Y1 I-1 F10\nM30\nX2 Y1 I1"
    plan = plan_resume(source, 5, TOOLS, current_tool=1)
    assert plan.body == ("M30", "X2 Y1 I1")
