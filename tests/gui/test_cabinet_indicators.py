from dataclasses import replace

import pytest

from gui.components.cycle_status import CabinetLamps
from machine.interface import Freshness, HalPin, OperatingMode, link_block_reason


@pytest.mark.parametrize("mode", [OperatingMode.SIM, OperatingMode.LIVE])
def test_cabinet_inputs_have_independent_availability(qtbot, mock, mode):
    tab = CabinetLamps()
    qtbot.addWidget(tab)
    show = tab.update_snapshot
    tab.update_snapshot = lambda s: show(s, link_block_reason(s))
    start = HalPin("cycle-start", "BIT", "IN", True, True)
    pause = HalPin("cycle-pause", "BIT", "IN", True, False)
    panel = replace(mock.snapshot.panel, connected=False, knob_state="absent",
                    start_pressed=True, pause_pressed=False)
    snap = replace(mock.snapshot, mode=mode, panel=panel, hal_pins=(start, pause))
    tab.update_snapshot(snap)
    assert tab.lamp_start.on and not tab.lamp_pause.on
    assert tab.lamp_pause.text() == "PAUSE"
    for pins in ((pause,), (replace(start, bound=False), pause),
                 (replace(start, value=None), pause)):
        tab.update_snapshot(replace(snap, hal_pins=pins))
        assert not tab.lamp_start.on and tab.lamp_start.text() == "START ?"
        assert tab.lamp_pause.text() == "PAUSE"
    tab.update_snapshot(replace(snap, hal_pins=(start,)))
    assert tab.lamp_start.on and tab.lamp_pause.text() == "PAUSE ?"
    tab.update_snapshot(replace(snap, freshness=Freshness.STALE))
    assert all(not lamp.on and lamp.text().endswith("?")
               for lamp in (tab.lamp_start, tab.lamp_pause))
    tab.update_snapshot(snap)
    assert tab.lamp_start.on and tab.lamp_start.text() == "START"
    assert "released" in tab.lamp_pause.toolTip()
    tab.update_snapshot(replace(snap, mode=OperatingMode.OFFLINE, hal_pins=(),
                                panel=replace(panel, connected=True)))
    assert tab.lamp_start.on and tab.lamp_pause.text() == "PAUSE"
