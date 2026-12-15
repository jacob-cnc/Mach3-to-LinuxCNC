"""Resume reproduces manual prompts independently of prior controller state."""
import pytest

from machine.resume import plan_resume
from tests.logic.test_resume import PROG, TOOLS


@pytest.mark.parametrize("codes,expected", [
    ([], []), (["M7"], ["M7"]), (["M8"], ["M8"]),
    (["M7", "M8"], ["M7", "M8"]), (["M8", "M7"], ["M7", "M8"]),
    (["M7", "M7"], ["M7"]), (["M7", "M8", "M9"], []),
    (["M7", "M9", "M8"], ["M8"]), (["M8", "M9", "M7"], ["M7"]),
])
def test_resume_manual_prompts(codes, expected):
    source = PROG.replace("M8\n", "".join(code + "\n" for code in codes))
    line = source.splitlines().index("G1 Y0.75") + 1
    plan = plan_resume(source, line, TOOLS, current_tool=0)
    assert [s for s in plan.preamble if s in {"M7", "M8", "M9"}] == ["M9", *expected]
    assert plan.preamble.index("M9") < plan.preamble.index("G0 X2 Y0.25")
    assert list(plan.body) == source.splitlines()[line - 1:]
    summary = next(s for s in plan.summary if "manual pumps" in s)
    assert ("no request" in summary) == (not expected)
    for code in ("M7", "M8"):
        assert (code in summary) == (code in expected)
