import pytest

from machine.gcode_sim import Reader, detect_initial_units
from machine.program_subset import forward_problem, scan
from machine.resume import ResumeError, plan_resume
from tests.logic.test_resume import TOOLS


@pytest.mark.parametrize("declaration", [
    "G20 G21", "g21g20", "G020 G20.0", "G21.1", "G21.01", "G19.99",
    "G20.000000000000000001", "G21 (comment) g21",
])
def test_ambiguous_block_refused(declaration):
    line = f"{declaration} G17 G90 G94 G54 G0 X1 Y1 Z0"
    source = line + "\nG1 X2 F10\nM2"
    assert detect_initial_units(source) is None
    result = scan(source)
    assert not result.ok and "G20/G21" in result.reason
    assert "line 1" in forward_problem(source)
    with pytest.raises(ResumeError, match="G20/G21"):
        plan_resume(source, 2, TOOLS, current_tool=1)
    reader = Reader(units="G21")
    block = reader.read_line(1, line)
    assert block.unsupported and not block.moves
    assert reader.units == "G21" and reader.pos == [0, 0, 0]


@pytest.mark.parametrize("code,expected", [
    ("N5 g020.000 (G21)", "G20"), ("(G20) g021.0 ;G20", "G21"),
    ("G1 X1 F10 G20", "G20"), ("G2 I1\nG20", None),
])
def test_unit_spelling_and_first_move(code, expected):
    assert detect_initial_units(code) == expected
