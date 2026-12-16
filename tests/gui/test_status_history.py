"""Status changes survive a manual export without manufacturing command rows."""
from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path

from gui.setup.diagnostics_tab import DiagnosticsTab
from machine.interface import Freshness


def test_status_history(qtbot, mock, tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    good = mock.poll()
    before = list(mock.command_log)
    tab.update_snapshot(good)
    tab.update_snapshot(replace(good, sequence=10))
    tab.add_controller_message("event")
    tab.update_snapshot(replace(good, freshness=Freshness.STALE))
    gone = replace(good, connected=False, freshness=Freshness.MISSING, fault_reason="lost")
    tab.update_snapshot(gone)
    tab.update_snapshot(gone)
    tab.update_snapshot(good)
    tab.save_log.click()
    path, = (tmp_path / "Industry Mill Logs").glob("*.json")
    data = json.loads(path.read_text(encoding="utf8"))
    assert data["discarded_status_changes"] == data["missing_rows"] == 0
    assert [r["detail"] for r in data["rows"]] == ["event"]
    changes = data["status_changes"]
    assert [r["after_rows"] for r in changes] == [0, 1, 1, 1]
    assert [r["freshness"] for r in changes] == ["fresh", "stale", "missing", "fresh"]
    assert changes[2]["reported_reason"] == "lost"
    for r in changes[1:3]:
        assert r["power"] is None and r["program_state"] is None
    assert changes[-1]["power"] == good.power.value
    assert all(datetime.fromisoformat(r["observed_utc"]).utcoffset() == timedelta()
               for r in changes)
    other = DiagnosticsTab()
    qtbot.addWidget(other)
    assert other._session != data["display_session"] == tab._session
    assert list(mock.command_log) == before


def test_bounded_history(qtbot, mock):
    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    for i in range(515):
        tab._record_status(replace(mock.snapshot, sequence=i, fault_reason=str(i)))
    assert len(tab._transitions) == 512
    assert tab._transitions[0]["sequence"] == 3
    assert tab._discarded == 3 and tab._missing_rows == 0
