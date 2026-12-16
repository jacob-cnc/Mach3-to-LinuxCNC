from gui.manual.manual_tab import ManualTab
from gui.run.run_tab import RunTab
from gui.unit_state import UnitState
from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import FakeComp, fake_linuxcnc, write_ini


def test_override_readback(qtbot, tmp_path):
    module, stat, commands = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    backend._comp = FakeComp({"feed-override": 1.0, "spindle-override": 1.0, "rapid-select": 2})
    backend._bound = set(backend._comp)
    units = UnitState()
    manual = ManualTab(backend, units, None)
    run = RunTab(backend, units)
    qtbot.addWidget(manual)
    qtbot.addWidget(run)

    def display():
        snap = backend.poll()
        assert snap.connected
        manual.update_snapshot(snap)
        run.update_snapshot(snap)
        return " / ".join(run.ovr[k][1].text().strip().replace(" ", "") for k in ("feed", "spindle", "rapid"))

    assert display() == "100% / -- / 100%"
    req, applied, chip = run.ovr["spindle"]
    assert req.text().strip() == "100 %" and applied.text() == "--"
    assert "unavailable" in chip.text()
    stat.feedrate = float("nan")
    stat.rapidrate = -1
    stat.spindle[0]["override"] = 0.75
    assert display() == "-- / 75% / --"
    assert applied.text().strip() == "75 %" and chip.text() == "ok"
    stat.feedrate = 0
    stat.rapidrate = 0.25
    stat.spindle[0]["override"] = float("inf")
    assert display() == "0% / -- / 25%"
    assert not commands
