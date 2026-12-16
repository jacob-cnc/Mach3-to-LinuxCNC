import sys

from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini
from tests.window_recovery import check_recovery


def test_window_recovery(qapp, tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "hal", None)
    ini = write_ini(tmp_path, "sim")
    with open(ini, "a") as profile:
        profile.write("[TRAJ]\nLINEAR_UNITS = inch\n")
    module, stat, commands = fake_linuxcnc(ini)
    stat.joint = [dict(velocity=0, min_hard_limit=False, max_hard_limit=False,
                       override_limits=False, ferror_current=-i * 0.0001,
                       ferror_highmark=i * 0.0002) for i in (1, 2, 3)]
    check_recovery(lambda: LiveBackend(OperatingMode.SIM, linuxcnc_module=module), monkeypatch, tmp_path)
    assert not commands
