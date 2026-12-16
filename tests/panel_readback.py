"""Compare a SIM panel snapshot with its own raw pin table, without polling."""
from machine.interface import Freshness, OperatingMode


def check_panel(s):
    assert s.mode is OperatingMode.SIM and s.connected and s.freshness is Freshness.FRESH
    panel = s.panel
    assert panel.connected
    pins = {p.name: p for p in s.hal_pins}
    assert len(pins) == len(s.hal_pins)

    def expect(name, logical):
        assert name in pins, name
        pin = pins[name]
        assert pin.bound and pin.value is not None, name
        assert pin.value == logical, (name, pin.value, logical)

    expect("wheel-data-valid", True)
    expect("wheel-data-stable", True)
    for i, axis in enumerate("xyz"):
        expect("mpg-" + axis, panel.wheel_counts[i])
    expect("cycle-start", panel.start_pressed)
    expect("cycle-pause", panel.pause_pressed)
    for name, channel in (("feed-override", panel.feed), ("spindle-override", panel.spindle)):
        expect(name, channel.requested)
        assert channel.valid and not channel.stale, name
    expect("rapid-select", panel.rapid_code)
    fraction = {1: .05, 2: .25, 3: .50, 4: 1.0}.get(panel.rapid_code)
    assert panel.rapid.requested == fraction and panel.rapid.valid == (fraction is not None)
    jog = pins["jog-select"]
    assert jog.bound and jog.value is not None
    assert panel.knob_detent == (jog.value if jog.value in (1, 2, 3, 4) else None)
    expect("jog-enable", not panel.jog_block_reason)
