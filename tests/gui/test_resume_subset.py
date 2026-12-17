"""An omitted prefix must not hide source violations in enforced profiles."""
import pytest

from machine.interface import OperatingMode
from machine.program_subset import scan
from machine.resume import ResumeError, plan_resume
from tests.gui.test_resume_source import tab  # noqa: F401
from tests.gui.test_run_resume import PROGRAM


@pytest.mark.parametrize("extra", ["G43 H2", "G4", "G18\nG17", "G53 G0 X0 Z0"])
def test_refuse_omitted_source_violation(tab, mock, extra):
    source = PROGRAM.replace("G0 Z0.25", extra + "\nG0 Z0.25", 1)
    assert tab.gate.load(source.encode(), "prefix.ngc").ok
    mock.mode = OperatingMode.SIM  # exercise the enforced path on the mock only
    snap = mock.poll()
    tab.gate.poll(snap)
    tab.update_snapshot(snap)
    line = source.splitlines().index("G1 Y1.0") + 1
    tab.spin_line.setValue(line)
    tools = {t.number: t for t in snap.tools}
    original = scan(source, set(tools))
    assert not original.ok and original.line == 7
    if extra == "G43 H2":
        # The planner independently refuses a mismatched active register.
        with pytest.raises(ResumeError, match="length register H2 does not match T1"):
            plan_resume(source, line, tools, current_tool=snap.tool)
    else:
        plan = plan_resume(source, line, tools, current_tool=snap.tool)
        assert scan(plan.text, set(tools), len(plan.preamble), snap.tool).ok
    prior = tab.gate.loaded
    history = list(mock.command_log)
    tab.confirm = lambda plan: pytest.fail("invalid source reached confirmation")
    assert tab.request_resume() is None
    assert original.summary() in tab.chip_resume.text()
    assert tab.gate.loaded is prior and tab.resume is None
    assert mock.command_log == history


def test_valid_source_reaches_confirmation_without_approval(tab, mock):
    mock.mode = OperatingMode.SIM
    shown = []
    tab.confirm = lambda plan: shown.append(plan) or False
    history = list(mock.command_log)
    assert tab.request_resume() is None
    assert len(shown) == 1 and tab.resume is None
    assert mock.command_log == history
