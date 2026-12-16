import sys

from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini
from tests.window_recovery import check_recovery


def test_window_recovery(qapp, tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "hal", None)
    module, _, commands = fake_linuxcnc(write_ini(tmp_path, "sim"))
    check_recovery(lambda: LiveBackend(OperatingMode.SIM, linuxcnc_module=module), monkeypatch)
    assert not commands
