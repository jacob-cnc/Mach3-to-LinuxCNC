"""Distinguish a real last position from default and stale samples."""
from dataclasses import replace

import pytest

from gui.components.status_ribbon import StatusRibbon
from gui.unit_state import UnitState
from machine.cycle import ProgramState
from machine.interface import AxisState, Freshness, MachineSnapshot, PowerState


@pytest.mark.parametrize("connected,quality,caption", [
    (False, Freshness.MISSING, "NO LINK"),
    (True, Freshness.MISSING, "MISSING"),
    (True, Freshness.STALE, "STALE"),
])
def test_ribbon_position_history(qtbot, mock, connected, quality, caption):
    units = UnitState()
    ribbon = StatusRibbon(mock.mode, units)
    qtbot.addWidget(ribbon)
    missing = MachineSnapshot(mock.mode, connected=connected, freshness=quality)
    ribbon.update_snapshot(missing)
    assert ribbon.chip_link.text() == caption
    assert "last received" not in ribbon.dro_caption.text()
    assert all(label.text() == "--" for label in ribbon.dro.values())
    assert ribbon.chip_power.text() == "UNKNOWN"

    current = replace(mock.snapshot, axes=(AxisState(machine_in=2, work_in=-1),) * 3,
                      power=PowerState.ON, tool=8, program_units="G21",
                      program_state=ProgramState.RUNNING)
    ribbon.update_snapshot(current)
    assert ribbon.dro["X"].text() == units.length(-1)
    ribbon.update_snapshot(missing)
    assert "last received" in ribbon.dro_caption.text()
    assert ribbon.dro["X"].text() == units.length(-1)
    ribbon.btn_coords.click()
    units.toggle()
    assert ribbon.dro["X"].text() == units.length(2)
    assert ribbon.chip_power.text() == ribbon.chip_state.text() == "UNKNOWN"
    assert ribbon.chip_gunits.text() == "--"
    assert "--" in ribbon.lbl_tool.text()
    ribbon.update_snapshot(replace(current, axes=(AxisState(machine_in=3),) * 3))
    assert ribbon.dro["X"].text() == units.length(3)
    assert ribbon.dro_caption.text() == "MACHINE"
    assert ribbon.chip_power.text() == "ON"
    assert ribbon.chip_state.text() == "RUNNING"
    assert ribbon.chip_gunits.text() == "G21"
    assert ribbon.lbl_tool.text().strip().endswith("8")
    assert not mock.command_log
