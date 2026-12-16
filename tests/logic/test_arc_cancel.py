"""Keep cancelled motion and invalid XY arc centres out of the offline path."""
import pytest

from machine.gcode_sim import read_program
from machine.program_subset import scan

SETUP = "G20 G17 G90 G94 G54 G91.1\nG0 X1 Y1\nF10\n"


@pytest.mark.parametrize("body,reason", [
    ("G1 X1 I1", "outside G2/G3"),
    ("G80 G2 I1", "conflicting"),
    ("G2 G80 I1", "conflicting"),
    ("G2 G3 I1", "conflicting"),
    ("G2 X2", "arc needs I/J"),
    ("G0 J1", "outside G2/G3"),
    ("G2 I0 J0", "nonzero"),
    ("G3 J-0", "nonzero"),
    ("G3 I1 I2", "duplicate"),
    ("G2 J1 J1", "duplicate"),
    ("G2 I1\nG80\nI1", "outside G2/G3"),
    ("G1 X1\nG80\nX2", "motion cancelled"),
    ("G2 I1\nI0", "nonzero"),
])
def test_invalid_motion(body, reason):
    result = scan(SETUP + body)
    assert not result.ok and reason in result.reason
    assert result.line == 4 + body.count("\n")
    last = read_program(SETUP + body)[-1]
    assert last.unsupported and not last.moves


@pytest.mark.parametrize("body", [
    "G2 I1\nI1", "G3 J1\nJ1", "G2 I1\nG80\nG1 X2",
    "G1 X2\nG80\nG3 I0 J1", "G2 I1\nG80\nG0 Y2",
])
def test_explicit_restart_and_repeated_arcs(body):
    assert scan(SETUP + body).ok
    blocks = read_program(SETUP + body)
    assert not any(b.unsupported for b in blocks)
    assert len(blocks[-1].moves) == 1
