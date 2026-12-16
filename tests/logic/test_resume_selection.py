"""Tool selection at the boundary between skipped and resumed blocks."""
import pytest

from machine.resume import ResumeError, plan_resume
from tests.logic.test_resume import TOOLS


def plan(change, pending="", current=1):
    source = ("G20 G17 G90 G94 G54\nT1 M6\n" + change + "\nG43 H2\n"
              "G0 X1 Y1 Z0.25\nG1 Z-0.1 F5\n" + pending + "M6\nM2")
    return plan_resume(source, len(source.splitlines()) - 1, TOOLS, current_tool=current)


def test_tool_selection_precedes_change_in_either_word_order():
    normal = plan("T2 M6")
    for block in ("M6 T2", "M06T02"):
        result = plan(block)
        assert result.preamble == normal.preamble
        assert result.summary == normal.summary


@pytest.mark.parametrize("current", [1, 2])
def test_restore_selection_without_replacing_loaded_tool(current):
    result = plan("T2 M6", "T1\n", current)
    assert result.preamble.index("G43 H2") < result.preamble.index("T1")
    assert "T1 M6" not in result.preamble
    assert "preselect T1" in " ".join(result.summary)


def test_unknown_pending_tool_cannot_be_restored():
    with pytest.raises(ResumeError, match="T9"):
        plan("T2 M6", "T9\n")
