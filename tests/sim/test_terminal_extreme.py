"""Standalone interpreter evidence for a final inherited XY arc. No controller."""
import pytest

from machine.gcode_sim import read_program
from machine.interface import ToolEntry
from machine.program_check import check_program, find_rs274
from machine.resume import plan_resume
from tests.sim.test_program_check_rs274 import sim_copy


def cases():
    for units, one, two in (("G20", "1", "2"), ("G21", "25.4", "50.8")):
        for mode in ("G2", "G3"):
            for last in (f"M02 X{two} Y{one} I{one}", f"I{one} M30"):
                source = (f"{units} G17 G90 G91.1 G94 G54\nT1 M6\nG0 X{two} Y{one} Z0\n"
                          f"{mode} X0 Y{one} I-{one} F10\nF5\nN60 {last}\n")
                plan = plan_resume(source, 5, {1: ToolEntry(1, 1, .125)}, current_tool=1)
                # Both final arcs start at the leftmost point of a unit circle.
                # Only the final arc can reach this Y extreme.
                yield source, plan, mode == "G2", (2 if mode == "G2" else 0)


def test_preview_terminal_extreme():
    for source, plan, high, y in cases():
        for text in (source, plan.text):
            block = read_program(text)[-1]
            assert block.end_program and len(block.moves) == 1
            move = block.moves[0]
            assert move.kind == "arc"
            assert (max if high else min)(p[1] for p in move.points) == pytest.approx(y)


@pytest.mark.skipif(find_rs274() is None, reason="standalone LinuxCNC interpreter required")
def test_rs274_terminal_extreme(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    for source, plan, high, y in cases():
        for text, resumed in ((source, False), (plan.text, True)):
            result = check_program(text, ini, tool=1)
            assert result.passed, (text, result.summary())
            ext = result.extents
            actual = (ext.hi if high else ext.lo)[1]
            line = ext.lines[1][int(high)]
            assert actual == pytest.approx(y + 2.0, abs=1e-5), (text, actual)
            assert (plan.source_line(line) if resumed else line) == 6
            print("Terminal arc", source.splitlines()[3], source.splitlines()[-1],
                  "resume" if resumed else "original", "machine Y", actual, "line", line)
