"""Guided resume must reject an unreproducible initial tool state before review."""
from dataclasses import replace

import pytest

from machine.interface import OperatingMode
from tests.gui.test_resume_source import tab  # noqa: F401


@pytest.mark.parametrize("case", ["source", "missing", "unknown"])
def test_tool_problem_blocks_confirmation_and_recovers(tab, mock, case):
    mock.mode = OperatingMode.SIM
    clean = mock.poll()
    if case == "source":
        bad = replace(clean, tool_source_warning="tool table changed")
        expected = "tool table changed"
    else:
        value = float("nan") if case == "unknown" else 1.25
        bad = replace(clean, tool=0, offsets=replace(clean.offsets, tool_length_in=value))
        expected = "length"
    shown = []
    tab.confirm = lambda plan: shown.append(plan) or False
    loaded = tab.gate.loaded
    history = list(mock.command_log)
    tab.gate.poll(bad)
    tab.update_snapshot(bad)
    assert tab.request_resume() is None
    assert not shown
    assert expected in tab.chip_resume.text()
    assert tab.gate.loaded is loaded and tab.resume is None
    tab.gate.poll(clean)
    tab.update_snapshot(clean)
    assert tab.request_resume() is None
    assert len(shown) == 1 and tab.resume is None
    assert mock.command_log == history
