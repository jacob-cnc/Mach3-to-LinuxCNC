"""Exercise the SIM assertion helper with an injected controller."""
from dataclasses import replace

import pytest

from machine.interface import Freshness, OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import FakeComp, fake_linuxcnc, write_ini
from tests.panel_readback import check_panel


@pytest.fixture
def panel_backend(tmp_path):
    module, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    b._comp = FakeComp({"wheel-data-valid": True, "wheel-data-stable": True,
                        "mpg-x": -2, "mpg-y": 0, "mpg-z": 5, "cycle-start": True,
                        "cycle-pause": False, "feed-override": 0.0, "spindle-override": 1.0,
                        "jog-select": 2, "rapid-select": 2, "jog-enable": True})
    b._bound = set(b._comp)
    return b


def test_every_panel_pin_checked(panel_backend):
    s = panel_backend.poll()
    check_panel(s)
    for name in panel_backend._bound:
        for change in (dict(bound=False), dict(value=None), dict(value=99)):
            pins = tuple(replace(p, **change) if p.name == name else p for p in s.hal_pins)
            with pytest.raises(AssertionError):
                check_panel(replace(s, hal_pins=pins))
    with pytest.raises(AssertionError):
        check_panel(replace(s, freshness=Freshness.STALE))


def test_panel_selector_and_button_transitions(panel_backend):
    for code in range(7):
        panel_backend._comp.update({"rapid-select": code, "jog-select": code,
                                    "cycle-start": False, "cycle-pause": True,
                                    "jog-enable": False})
        check_panel(panel_backend.poll())


def test_recovering_wheels_do_not_mask_cabinet_or_overrides(panel_backend):
    comp = panel_backend._comp
    for valid, stable in [(False, True), (None, True), (True, False), (True, None)]:
        comp.update({"wheel-data-valid": valid, "wheel-data-stable": stable})
        sample = panel_backend.poll()
        assert sample.panel.start_pressed and sample.panel.feed.requested == 0.0
        assert sample.panel.jog_block_reason.startswith("wheel")
        assert all(p.value is None for p in sample.hal_pins if p.name.startswith("mpg-"))
    comp.update({"wheel-data-valid": True, "wheel-data-stable": True})
    check_panel(panel_backend.poll())
