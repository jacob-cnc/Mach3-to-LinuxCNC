"""A connected transport can still have no machine sample."""
from dataclasses import replace

import pytest

from gui.setup.diagnostics_tab import DiagnosticsTab
from machine.interface import Diagnostic, Freshness, HalPin, MachineSnapshot, OperatingMode


@pytest.mark.parametrize("mode", [OperatingMode.OFFLINE, OperatingMode.SIM])
def test_missing_is_not_stale(qtbot, mode):
    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    empty = MachineSnapshot(mode, connected=True, freshness=Freshness.MISSING)
    fresh = replace(empty, freshness=Freshness.FRESH,
                    diagnostics={"O00": Diagnostic(True, True)},
                    hal_pins=(HalPin("example", "BIT", "IN", True, True),))
    for missing in (empty, replace(fresh, freshness=Freshness.MISSING)):
        tab.update_snapshot(missing)
        assert tab.hal.rowCount() == 0
        assert "missing" in tab.link_note.text().lower()
        assert "last received" not in tab.link_note.text()
        for row in tab._row.values():
            assert tab.table.item(row, 4).text() == ""
            assert tab.table.item(row, 5).text() == "--"
        tab.update_snapshot(fresh)
        assert tab.table.item(tab._row["O00"], 5).text() == "ON"
        assert tab.hal.rowCount() == 1
        tab.update_snapshot(replace(fresh, freshness=Freshness.STALE))
        assert tab.table.item(tab._row["O00"], 5).text() == "stale: ON"
        assert tab.hal.item(0, 4).text().startswith("stale:")
