"""LinuxCNC 2.9.6 hal.connect returns False for success, True on error."""
from types import SimpleNamespace

import pytest

from machine.interface import OperatingMode
from machine.dry_run_hal import DRY_RUN_PINS
from machine.live_backend import COMPOUND_PINS, GUI_PINS, LiveBackend

SIM_PINS = GUI_PINS + DRY_RUN_PINS + COMPOUND_PINS     # SIM also creates the compound jog pins
from tests.backend.test_live_backend import fake_linuxcnc, write_ini


class Component(dict):
    def newpin(self, name, typ, direction):
        self[name] = True

    def ready(self):
        pass


@pytest.mark.parametrize("error", [True, None])
@pytest.mark.parametrize("failed", ["estop-ok", "estop-ok-valid", "cycle-start",
                                    "mpg-x", "mill-single-block", "tool-changed"])
def test_failed_connection_not_reported_as_bound(tmp_path, failed, error):
    mod, _, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    component = Component()
    hal = SimpleNamespace(
        HAL_BIT=1, HAL_FLOAT=2, HAL_S32=3, HAL_IN=4, HAL_OUT=5,
        component=lambda name: component,
        get_info_signals=lambda: [{"NAME": name} for name, _, _ in SIM_PINS],
        connect=lambda pin, signal: error if signal == failed else False,
    )
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod, hal_module=hal)
    s = b.poll()
    pins = {p.name: p for p in s.hal_pins}
    assert s.connected and len(pins) == len(SIM_PINS)
    assert {p.name for p in pins.values() if not p.bound} == {failed}
    assert b._get(failed) is None
    if failed.startswith("estop-ok"):
        assert not s.statuses["I09"].permits and not b.estop_reset().ok
    if failed == "mill-single-block":
        assert not b.set_single_block(False).ok
        assert component[failed] is True
    assert not calls
