"""Render an existing endpoint without access to the controller."""
from gui.components.status_ribbon import StatusRibbon
from gui.unit_state import UnitState
from machine.interface import Freshness, OperatingMode


def check_display(snapshot):
    assert snapshot.mode is OperatingMode.SIM and snapshot.connected
    assert snapshot.freshness is Freshness.FRESH and len(snapshot.axes) == 3
    units = UnitState()
    ribbon = StatusRibbon(snapshot.mode, units)
    try:
        ribbon.update_snapshot(snapshot)
        for frame in ("WORK", "MACHINE", "WORK"):
            if ribbon.dro_caption.text() != frame:
                ribbon.btn_coords.click()
            assert ribbon.dro_caption.text() == frame
            for metric in (False, True, False):
                (ribbon.btn_mm if metric else ribbon.btn_in).click()
                assert units.is_metric == metric
                assert ribbon.dro_caption.text() == frame
                for letter, axis in zip("XYZ", snapshot.axes):
                    inches = axis.work_in if frame == "WORK" else axis.machine_in
                    expected = f"{inches * 25.4:+.3f}" if metric else f"{inches:+.4f}"
                    actual = ribbon.dro[letter].text()
                    assert actual == expected, (frame, metric, letter, actual, expected)
    finally:
        ribbon.close()
