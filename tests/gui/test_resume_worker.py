"""Keep Qt polling during review and discard obsolete results."""
from dataclasses import replace
from pathlib import Path
import threading

import pytest
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication

from gui.run import run_tab
from machine.interface import OperatingMode
from tests.gui.test_resume_source import tab  # noqa: F401
from tests.gui.test_run_resume import PROGRAM


@pytest.mark.parametrize("case", ["valid", "cancel", "setup", "bytes", "line", "error"])
def test_worker_review(tab, mock, qtbot, monkeypatch, case):
    text = PROGRAM + "(padding)\n" * 1000
    assert tab.gate.load(text.encode(), "large.ngc").ok
    mock.mode = OperatingMode.SIM
    snap = mock.poll()
    tab.gate.poll(snap)
    tab.update_snapshot(snap)
    tab.spin_line.setValue(11)
    prior = tab.gate.loaded
    history = list(mock.command_log)
    release = threading.Event()
    complete = threading.Event()
    worker, shown, ticks = [], [], []
    original = run_tab._plan_source

    def slow(*inputs):
        worker.append(threading.get_ident())
        try:
            assert release.wait(5)
            if case == "error":
                raise RuntimeError("private source")
            return original(*inputs)
        finally:
            complete.set()

    def tick():
        if not worker:
            return
        ticks.append(threading.get_ident())
        tab.update_snapshot(mock.poll())
        if len(ticks) != 3:
            return
        timer.stop()
        assert tab.request_resume() is None
        if case == "setup":
            tab.update_snapshot(replace(snap, tool=1))
            tab.update_snapshot(snap)
        elif case == "bytes":
            path = Path(prior.path)
            path.chmod(0o644)
            path.write_bytes(b"(changed)")
        elif case == "line":
            tab.spin_line.setValue(12)
        elif case == "cancel":
            QApplication.activeModalWidget().reject()
        release.set()

    monkeypatch.setattr(run_tab, "_plan_source", slow)
    tab.confirm = lambda plan: shown.append(plan.line) or False
    timer = QTimer(tab)
    timer.timeout.connect(tick)
    timer.start(5)
    try:
        assert tab.request_resume() is None
    finally:
        timer.stop()
        release.set()
    qtbot.waitUntil(complete.is_set)
    assert ticks == [threading.get_ident()] * 3
    assert len(worker) == 1 and worker[0] != ticks[0]
    assert shown == ([11] if case == "valid" else [])
    assert "private source" not in tab.chip_resume.text()
    assert tab._confirm_key is None
    assert tab.gate.loaded is prior and mock.command_log == history
