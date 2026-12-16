"""Offline reconstruction of M6 effects in the reviewed SIM profile."""
import pytest

from machine.resume import ResumeError, plan_resume
from tests.logic.test_resume import TOOLS


def resume(blocks, inherited=False):
    source = ("G20 G17 G90 G94 G54\nT1 M6\nS1200 M3\n" + blocks +
              "\nG0 X1 Y1 Z0.25\nG1 Z-0.1 F5\nG1 X2\nM2")
    return plan_resume(source, len(source.splitlines()) - 1, TOOLS,
                       current_tool=1, tlo_active=inherited)


@pytest.mark.parametrize("blocks,inherited", [
    ("G43 H1\nT2 M6", False),
    ("T2 M6", True),
    ("T2 M6\nG43 H1", False),
])
def test_no_substitution_for_prior_register(blocks, inherited):
    with pytest.raises(ResumeError, match="length"):
        resume(blocks, inherited)


@pytest.mark.parametrize("blocks", ["T2 M6\nG49", "T2 M6\nG43 H2", "T1 M6"])
def test_change_does_not_replay_old_spindle_start(blocks):
    result = resume(blocks)
    assert result.modal.spindle == "M5"
    assert "Spindle stays off" in " ".join(result.summary)
    assert not any("M3" in block or "G4 P" in block for block in result.preamble)


@pytest.mark.parametrize("blocks", ["T2 M6\nG43 H2\nM3", "M3 T2 M6 G43 H2"])
def test_new_start_and_length_apply_after_change(blocks):
    result = resume(blocks)
    assert "G43 H2" in result.preamble
    assert "S1200 M3" in result.preamble
