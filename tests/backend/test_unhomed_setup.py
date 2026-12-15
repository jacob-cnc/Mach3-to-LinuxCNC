"""Distinguish powered, unreferenced setup from a disabled machine."""
from dataclasses import replace

import pytest

from machine.interface import CommandStatus, OperatingMode, PowerState
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini
from tests.conftest import ready, run


CASES = [
    ("mdi", ("G55",)),
    ("set_work_offset", ("G55", {0: 1.25})),
    ("select_wcs", ("G55",)),
    ("clear_g92", ()),
    ("touch_off", (0, 0.5)),
    ("change_tool", (1,)),
]


@pytest.mark.parametrize("command,args", CASES)
def test_powered_unhomed_setup(mock, clock, command, args):
    initial = ready(mock, clock, home=False)
    assert initial.power is PowerState.ON and not initial.all_homed
    action = getattr(mock, command)
    result = action(*args)
    assert result.status is CommandStatus.REJECTED and "not homed" in result.reason
    snapshot = mock.poll()
    assert snapshot.offsets == initial.offsets
    assert snapshot.tool_change_request is None
    assert mock.home_all().ok
    assert run(mock, clock, 1.2).all_homed
    assert action(*args).ok


@pytest.mark.parametrize("command,args", CASES)
def test_one_unhomed_axis_prevents_dispatch(tmp_path, mock, clock, command, args):
    idle = ready(mock, clock)
    mod, _, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert backend.poll().connected
    axes = list(idle.axes)
    axes[2] = replace(axes[2], homed=False)
    backend._snap = replace(idle, mode=OperatingMode.SIM, axes=tuple(axes))
    calls.clear()
    result = getattr(backend, command)(*args)
    assert calls == []
    assert result.status is CommandStatus.REJECTED and "not homed" in result.reason
    backend._snap = replace(backend.snapshot, axes=idle.axes)
    assert getattr(backend, command)(*args).ok
    assert any(call[0] == "mdi" for call in calls)
