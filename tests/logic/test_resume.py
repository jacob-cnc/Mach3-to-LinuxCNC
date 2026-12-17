"""Guided run-from-line planner."""

import pytest

from machine.interface import ToolEntry
from machine.resume import ResumeError, plan_resume

TOOLS = {1: ToolEntry(1, 1.0, 0.25), 2: ToolEntry(2, 1.5, 0.125)}

PROG = """(demo)
G20 G17 G90 G94
G55
T2 M6 G43
S12000 M3
M8
G0 X0.25 Y0
G0 Z0.1
G1 Z-0.05 F10
G1 X1.75 F20
G3 X2.0 Y0.25 I0 J0.25
G1 Y0.75
M5 M9
M2
"""


def test_plan_restores_state_and_moves_to_start():
    p = plan_resume(PROG, 12, TOOLS, current_tool=0)     # line 12: G1 Y0.75
    pre = "\n".join(p.preamble)
    assert "G53 G0 Z-0.01" in pre                            # retract first, machine coords
    assert pre.index("G53 G0 Z-0.01") < pre.index("T2 M6") < pre.index("G43 H2")
    assert "G55 G17 G20 G90" in pre
    assert "S12000 M3" in pre and "G4 P3" in pre and "M8" in pre
    assert pre.index("S12000 M3") < pre.index("G0 X2 Y0.25")
    assert p.preamble[-2:] == ("G0 Z0.05", "G1 Z-0.05 F20")  # next block sets G1
    assert p.body[0] == "G1 Y0.75"
    assert p.modal.pos == [2.0, 0.25, -0.05]
    assert any("T2" in line for line in p.summary)


def test_line_mapping():
    p = plan_resume(PROG, 12, TOOLS)
    n = len(p.preamble)
    assert p.source_line(n) is None
    assert p.source_line(n + 1) == 12
    assert p.source_line(n + 3) == 14


def test_same_tool_skips_change_and_inherits_length_comp_when_program_does_not_set_it():
    prog = "G20 G90\nT1 M6\nF5\nG0 X1 Y1 Z0.1\nG1 Z-0.1\nG1 X2\n"
    p = plan_resume(prog, 6, TOOLS, current_tool=1)
    assert not any("M6" in line for line in p.preamble)
    assert "G49" in p.preamble and not any(l.startswith("G43") for l in p.preamble)
    p = plan_resume(prog, 6, TOOLS, current_tool=1, tlo_active=True)
    assert "G43 H1" in p.preamble and "as active now" in " ".join(p.summary)
    # The program's own G49 wins over the controller's state.
    p = plan_resume("G20 G90 G49\nT1 M6\nF5\nG0 X1 Y1 Z0\nG1 X2\n", 5, TOOLS,
                    current_tool=1, tlo_active=True)
    assert "G49" in p.preamble
    assert "Spindle stays off" in " ".join(p.summary)


def test_metric_program_clearance_in_mm():
    prog = "G21 G90\nT1 M6 G43\nF100\nG0 X10 Y10 Z5\nG1 Z-1\nG1 X20\n"
    p = plan_resume(prog, 6, TOOLS, current_tool=1)
    assert "G0 Z1.54" in p.preamble                     # -1 mm + 0.1 in = 1.54 mm
    assert "G1 Z-1 F100" in p.preamble


def test_restores_modal_arc_or_rapid_mode():
    prog = "G20 G90\nT1 M6\nF5\nG0 X0 Y0 Z0\nG2 X1 Y0 I0.5 J0\nX0 Y0 I-0.5 J0\n"
    p = plan_resume(prog, 6, TOOLS, current_tool=1)
    assert p.body[0] == "G2 X0 Y0 I-0.5 J0"
    assert "Restore inherited G2 on source line 6." in p.summary


@pytest.mark.parametrize("prog, line, why", [
    ("G20 G91\nT1 M6\nF5\nG0 X1 Y1 Z0\nG1 X1\n", 5, "G91"),
    ("G20 G90\nT1 M6\nF5\nG0 X1 Y1 Z0\nG41 D1\nG1 X1\n", 6, "cutter compensation"),
    ("G20 G90\nT1 M6\nF5\nG0 X1 Y1 Z0.1\nG81 Z-0.2 R0.1\nX2\n", 6, "without a known G98/G99"),
    ("G20 G90\nT1 M6\nF5\nG0 X1 Y1 Z0.1\nG98 G85 Z-0.2 R0.1\nX2\n", 6, "canned cycle G85"),
    ("G20 G90\nT1 M6\nF5\nG0 X1 Y1 Z0\nG92 X0\nG1 X1\n", 6, "G92"),
    ("G20 G90\nT1 M6\nF5\nG0 X1 Y1 Z0\no100 while [1]\nG1 X1\n", 6, "O-word"),
    ("G20 G90\nT1 M6\nF5\nG0 X1 Y1\nG1 X2\n", 5, "Z not set"),
    ("G20 G90\nT9 M6\nF5\nG0 X1 Y1 Z0\nG1 X2\n", 5, "T9 is not in the tool table"),
    ("G20 G90\nT1 M6\nG0 X1 Y1 Z0\nG1 X2\n", 4, "no feed"),
    ("G20 G90\nG93\nT1 M6\nF5\nG0 X1 Y1 Z0\nG1 X2\n", 6, "G93"),
    ("G20 G90\nT1 M6\nF5\nG0 X1 Y1 Z0\nG53 G0 Z0\nG1 X2\n", 6, "Z not set"),
    ("G20\n(comment)\n", 2, "no G-code"),
    ("G20\nG0 X1\n", 1, "line must be"),
])
def test_refusals(prog, line, why):
    with pytest.raises(ResumeError, match=why):
        plan_resume(prog, line, TOOLS)


def test_no_tool_uses_spindle_tool_or_refuses():
    prog = "G20 G90\nF5\nG0 X1 Y1 Z0\nG1 X2\n"
    with pytest.raises(ResumeError, match="no tool"):
        plan_resume(prog, 4, TOOLS, current_tool=0)
    p = plan_resume(prog, 4, TOOLS, current_tool=2)
    assert not any("M6" in l for l in p.preamble)
