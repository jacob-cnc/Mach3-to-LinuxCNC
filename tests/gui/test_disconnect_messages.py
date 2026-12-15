"""Controller messages are events even when the last good pose is retained."""
from types import SimpleNamespace

from gui.setup.diagnostics_tab import DiagnosticsTab
from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini


def test_loss_after_controller_message_does_not_republish(qtbot, tmp_path):
    mod, stat, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    events = iter([(1, "same error"), None, (1, "same error"), None])
    mod.error_channel = lambda: SimpleNamespace(poll=lambda: next(events, None))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    for _ in range(2):
        good = backend.poll()
        assert good.connected
        tab.update_snapshot(good)
    assert tab.log.rowCount() == 2
    stat.fail = True
    for _ in range(3):
        lost = backend.poll()
        assert not lost.connected and "connection lost" in lost.fault_reason
        assert lost.axes == good.axes
        tab.update_snapshot(lost)
    assert tab.log.rowCount() == 2
    assert not lost.messages
    assert not calls
