"""Offline snapshots exercise the HAL table across link changes."""
from dataclasses import replace

import pytest

from gui.setup.diagnostics_tab import DiagnosticsTab
from machine.interface import Diagnostic, Freshness, HalPin, MachineSnapshot, OperatingMode
from machine.live_backend import GUI_PINS


@pytest.mark.parametrize("mode", [OperatingMode.SIM, OperatingMode.LIVE])
def test_pin_freshness(qtbot, mode):
    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    pins = tuple(HalPin(name, typ, direction, i != 0, i if i else None)
                 for i, (name, typ, direction) in enumerate(GUI_PINS))
    fresh = MachineSnapshot(mode=mode, connected=True, freshness=Freshness.FRESH,
                            diagnostics={"O00": Diagnostic(True, False)}, hal_pins=pins)
    tab.update_snapshot(fresh)
    assert tab.hal.rowCount() == len(pins)
    for i, p in enumerate(pins):
        assert [tab.hal.item(i, c).text() for c in range(5)] == [
            p.name, p.type.lower(), p.direction.lower(),
            "linked" if i else "NOT LINKED", str(i) if i else "--"]
    tab.update_snapshot(replace(fresh, freshness=Freshness.STALE))
    assert tab.hal.item(1, 4).text() == "stale: 1"
    assert tab.hal.item(0, 4).text() == "--"
    assert "stale" in tab.hal_note.text().lower() and "1 pin(s)" in tab.hal_note.text()
    assert tab.table.item(tab._row["O00"], 4).text() == "stale: ON"
    tab.update_snapshot(replace(fresh, connected=False))
    assert not tab.hal.rowCount() and "disconnected" in tab.hal_note.text().lower()
    tab.update_snapshot(replace(fresh, hal_pins=()))
    assert "offline" not in tab.hal_note.text().lower()
    tab.update_snapshot(fresh)
    assert tab.hal.item(1, 4).text() == "1" and "stale" not in tab.hal_note.text().lower()
