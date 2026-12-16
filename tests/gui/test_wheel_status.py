from dataclasses import replace

from gui.manual.manual_tab import ManualTab
from gui.unit_state import UnitState
from machine.interface import HalPin, OperatingMode


def test_wheel_indicators_follow_panel_lock(qtbot, mock, monkeypatch):
    monkeypatch.setattr("gui.manual.manual_tab.manual_block_reason", lambda s: "")
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    panel = replace(mock.snapshot.panel, connected=True, knob_detent=1,
                    knob_state="ok", jog_block_reason="")
    snap = replace(mock.snapshot, panel=panel)
    tab.update_snapshot(snap)
    assert tab.wheel_state[0].text() == "ready"
    for reason in ("HAL jog-enable off", "manual mode required"):
        locked = replace(panel, jog_block_reason=reason, wheel_counts=(9, 0, 0))
        tab.update_snapshot(replace(snap, panel=locked))
        assert tab.wheel_state[0].text() == "locked"
        assert reason in tab.lbl_jog_block.text()
        tab.update_snapshot(replace(snap, panel=replace(panel, wheel_counts=(12, 0, 0))))
        assert tab.wheel_counts[0].text() == "+0"
        tab.update_snapshot(replace(snap, panel=replace(panel, wheel_counts=(15, 0, 0))))
        assert tab.wheel_counts[0].text() == "+3"
    for bad in (replace(panel, knob_detent=None, knob_state="reserved"),
                replace(panel, connected=False), replace(panel, knob_state="absent")):
        tab.update_snapshot(replace(snap, panel=bad))
        assert "Wheels active" not in tab.lbl_jog_block.text()
        assert tab.wheel_state[0].text() == "locked"


def test_missing_count_is_not_zero(qtbot, mock, monkeypatch):
    monkeypatch.setattr("gui.manual.manual_tab.manual_block_reason", lambda s: "")
    tab = ManualTab(mock, UnitState(), None)
    qtbot.addWidget(tab)
    panel = replace(mock.snapshot.panel, connected=True, knob_detent=1,
                    knob_state="ok", jog_block_reason="")
    pins = tuple(HalPin("mpg-" + a, "S32", "IN", True, 0) for a in "xyz")
    pins += (HalPin("jog-select", "S32", "IN", True, 1), HalPin("jog-enable", "BIT", "IN", True, True),)
    snap = replace(mock.snapshot, mode=OperatingMode.SIM, panel=panel, hal_pins=pins)
    tab.update_snapshot(snap)
    tab.update_snapshot(replace(snap, hal_pins=pins[1:]))
    assert tab.wheel_counts[0].text() == "--"
    assert tab.wheel_state[0].text() == "unknown"
    assert "Wheels active" not in tab.lbl_jog_block.text()
    tab.update_snapshot(replace(snap, panel=replace(panel, wheel_counts=(9, 2, 0)),
                                hal_pins=tuple(replace(p, value=v) for p, v in zip(pins, (9, 2, 0, 1, True)))))
    assert [c.text() for c in tab.wheel_counts] == ["+0", "+2", "+0"]

    tab.update_snapshot(replace(snap, hal_pins=pins[:-1]))
    assert all(w.text() == "unknown" for w in tab.wheel_state)
    assert "enable unknown" in tab.lbl_jog_block.text()

    tab.update_snapshot(replace(snap, hal_pins=pins[:3] + pins[-1:]))
    assert all(w.text() == "unknown" for w in tab.wheel_state)
    assert "selector unavailable" in tab.lbl_jog_block.text()
    assert "unavailable" in tab.lbl_per_count.text()
    tab.update_snapshot(snap)
    assert all(w.text() == "+0" for w in tab.wheel_counts)
