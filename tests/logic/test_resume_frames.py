"""A prior program position is valid only in its original coordinate frame."""
import pytest

from machine.program_subset import scan
from machine.resume import ResumeError, plan_resume
from tests.logic.test_resume import TOOLS


def program(change):
    text = ("G20 G90 G54 G17 G94\nT1 M6\nG43 H1\nG0 X1 Y1 Z0.25\n"
            "G1 Z-0.1 F5\n" + change + "\nG1 X2\nM2")
    return text, len(text.splitlines()) - 1


@pytest.mark.parametrize("change", ["G49", "T2 M6\nG43 H2", "G49\nG1 X1 Y2"])
def test_compensation_requires_new_z(change):
    source, line = program(change)
    assert scan(source, {1, 2}).ok
    with pytest.raises(ResumeError, match="Z not set"):
        plan_resume(source, line, TOOLS)


@pytest.mark.parametrize("change,reason", [
    ("G55", "X, Y, Z not set"), ("G55 G0 X3", "Y, Z not set"),
    ("G55\nG54", "X, Y, Z not set"), ("G21", "X, Y, Z not set"),
    ("G21 G0 X20 Y20 Z2", "no feed"), ("G21\nG20", "X, Y, Z not set"),
])
def test_frame_change(change, reason):
    with pytest.raises(ResumeError, match=reason):
        plan_resume(*program(change), TOOLS)


@pytest.mark.parametrize("change,pos,feed", [
    ("G49\nG0 Z0.2", [1, 1, .2], 5),
    ("T2 M6\nG43 H2 G0 Z0.3", [1, 1, .3], 5),
    ("G55 G0 X3 Y4 Z0.5", [3, 4, .5], 5),
    ("F120 G21 G0 X20 Y30 Z2", [20, 30, 2], 120),
    ("G20 G54", [1, 1, -.1], 5),
])
def test_new_absolute_values(change, pos, feed):
    plan = plan_resume(*program(change), TOOLS)
    assert plan.modal.pos == pos
    assert plan.modal.feed == feed
