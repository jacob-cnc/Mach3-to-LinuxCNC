"""Guided resume must refer to the same readable, reviewed source."""
from dataclasses import replace
from pathlib import Path
import tempfile

import pytest

from gui.run.run_tab import RunTab
from gui.unit_state import UnitState
from machine.interface import Freshness
from tests.conftest import ready
from tests.gui.test_run_resume import PROGRAM


@pytest.fixture
def tab(mock, clock, qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    ready(mock, clock)
    run = RunTab(mock, UnitState())
    qtbot.addWidget(run)
    assert run.gate.load(PROGRAM.replace("\n", "\r\n").encode(), "source.ngc").ok
    snap = mock.poll()
    run.gate.poll(snap)
    run.update_snapshot(snap)
    run.spin_line.setValue(11)
    return run


@pytest.mark.parametrize("case", ["missing", "removed", "stale"])
def test_unavailable_source_never_reaches_confirmation(tab, mock, tmp_path, case):
    snap = mock.snapshot
    if case == "missing":
        tab.update_snapshot(replace(snap, program_file=str(tmp_path / "missing.ngc")))
    elif case == "removed":
        path = Path(snap.program_file)
        path.chmod(0o644)
        path.unlink()
    else:
        tab.update_snapshot(replace(snap, freshness=Freshness.STALE))
    tab.confirm = lambda plan: pytest.fail("stale plan shown")
    count = len(mock.command_log)
    assert tab.request_resume() is None
    assert len(mock.command_log) == count
    if case == "missing":
        assert not tab._source_text and tab.lbl_units.text() == "-"
    if case != "removed":
        assert not tab.btn_run_from.isEnabled()


@pytest.mark.parametrize("case", ["tool", "reload", "stale", "bytes", "transient"])
def test_confirmation_rechecks_identity(tab, mock, case):
    calls = []

    def confirm(plan):
        calls.append(plan)
        snap = mock.snapshot
        if case == "tool":
            tab.update_snapshot(replace(snap, tool=1))
        elif case == "transient":
            tab.update_snapshot(replace(snap, tool=1))
            tab.update_snapshot(snap)
        elif case == "reload":
            assert tab.gate.load(PROGRAM.encode(), "new.ngc").ok
        elif case == "stale":
            tab.update_snapshot(replace(snap, freshness=Freshness.STALE))
        else:
            path = Path(snap.program_file)
            path.chmod(0o644)
            path.write_bytes(b"(changed)\n")
        return True

    tab.confirm = confirm
    count = len(mock.command_log)
    assert tab.request_resume() is None
    assert len(calls) == 1 and tab.resume is None
    assert len(mock.command_log) == count + int(case == "reload")


def test_cancel_restores_exact_crlf_bytes(tab, mock):
    source = tab.gate.loaded
    tab.confirm = lambda plan: True
    assert tab.request_resume()
    tab.update_snapshot(mock.poll())
    tab.cancel_resume()
    assert tab.resume is None
    assert tab.gate.loaded.digest == source.digest


def test_cancel_does_not_replace_a_newer_load(tab, mock):
    tab.confirm = lambda plan: True
    assert tab.request_resume()
    tab.update_snapshot(mock.poll())
    assert tab.gate.load(b"(replacement)\n", "replacement.ngc").ok
    count = len(mock.command_log)
    tab.cancel_resume()
    assert len(mock.command_log) == count
    assert tab.gate.loaded.name == "replacement.ngc"
