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


@pytest.mark.parametrize("failure", ["absent", "unlinked", "unreadable"])
def test_panel_defaults_are_not_measurements(qtbot, failure):
    from machine.interface import OverrideChannel, PanelState
    from machine.signals import Role, SIGNALS

    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    panel = PanelState(connected=True, wheel_counts=(0, 0, 0),
                       feed=OverrideChannel(0., 0., True),
                       spindle=OverrideChannel(1., 1., True),
                       rapid_code=1, knob_detent=1)
    signals = [s for s in SIGNALS if s.role in (Role.PANEL_ANALOG, Role.PANEL_BUTTON)]
    assert len(signals) == 9
    pins = tuple(HalPin(name, typ, direction, True, False if typ == "BIT" else 0)
                 for name, typ, direction in GUI_PINS)
    fresh = MachineSnapshot(mode=OperatingMode.SIM, connected=True, panel=panel,
                            hal_pins=pins, freshness=Freshness.FRESH)

    def read(sid):
        return tab.table.item(tab._row[sid], 5).text()

    tab.update_snapshot(fresh)
    assert read("P00") == "0 counts" and read("I10") == "released"
    for sig in signals:
        broken = list(pins)
        row = next(i for i, p in enumerate(pins) if p.name == sig.name)
        if failure == "absent":
            broken.pop(row)
        elif failure == "unlinked":
            broken[row] = replace(pins[row], bound=False)
        else:
            broken[row] = replace(pins[row], value=None)
        tab.update_snapshot(replace(fresh, hal_pins=tuple(broken)))
        assert read(sig.id) == "--"
        assert all(read(other.id) != "--" for other in signals if other != sig)
        if failure == "unlinked":
            assert tab.hal.item(row, 4).text() == "--"
    tab.update_snapshot(replace(fresh, hal_pins=()))
    assert all(read(sig.id) == "--" for sig in signals)
    tab.update_snapshot(fresh)
    assert all(read(sig.id) != "--" for sig in signals)
