"""A current snapshot may carry an older panel request."""
from dataclasses import replace

import pytest

from gui.setup.diagnostics_tab import DiagnosticsTab
from machine.interface import Freshness, OverrideChannel
from machine.mock_backend import MockBackend


@pytest.mark.parametrize("key,sid,text", [
    ("feed", "P03", "75%"), ("spindle", "P04", "75%"), ("rapid", "P05", "code 1"),
])
def test_independent_override_age(qtbot, key, sid, text):
    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    snap = MockBackend().snapshot
    panel = replace(snap.panel, rapid_code=1, rapid_state="ok")
    channel = OverrideChannel(0.75, 1.0, True)

    def show(value, freshness=Freshness.FRESH):
        tab.update_snapshot(replace(snap, panel=replace(panel, **{key: value}),
                                    freshness=freshness))
        return tab.table.item(tab._row[sid], 5).text()

    assert show(channel) == text
    old = replace(channel, stale=True)
    assert show(old) == "stale: " + text
    assert tab.table.item(tab._row["P00"], 5).text() == "0 counts"
    assert show(old, Freshness.STALE) == "stale: " + text
    assert show(replace(old, valid=False, requested=None)) == (
        "stale: code 1 INVALID" if key == "rapid" else "--")
    assert show(channel) == text
