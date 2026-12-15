"""Unexpected exceptions escaping poll must revoke the last good sample."""
import pytest

from gui.main_window import MainWindow
from machine.interface import Freshness, OperatingMode, ToolEntry
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401


def failure():
    raise RuntimeError("injected status failure")


@pytest.mark.parametrize("command", ["mdi", "set_tool", "abort"])
def test_poll_exception_rejects_commands(win, clock, monkeypatch, command):
    make_ready(win, clock)
    b = win.backend
    monkeypatch.setattr(b, "poll", failure)
    win.tick()
    args = {"mdi": ("G20",), "set_tool": (ToolEntry(5),), "abort": ()}
    result = getattr(b, command)(*args[command])
    assert not result.ok
    assert b.snapshot.freshness is Freshness.MISSING
    assert not b.snapshot.connected


def test_refresh_clears_request_history_and_approval(win, clock, monkeypatch):
    make_ready(win, clock)
    backend = win.backend
    generation = win.gate.generation
    before = len(backend.command_log)
    with monkeypatch.context() as patch:
        patch.setattr(backend, "poll", failure)
        win.tick()
        assert win.ribbon.chip_link.text() == "NO LINK"
        assert win._last_request_seen is None
        assert win.gate.generation > generation
        assert not win.tools.btn_save.isEnabled()
        assert "poll failed" in win.message_label.text()
    step(win, clock, 0.1)
    assert not backend.snapshot.connected
    backend.reconnect()
    step(win, clock, 0.1)
    assert backend.snapshot.connected
    assert win._last_request_seen == backend.snapshot.pending_start_request
    assert len(backend.command_log) == before


def test_live_adapter_drops_last_valid_sample(qtbot, tmp_path, monkeypatch):
    mod, stat, commands = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    window = MainWindow(backend, start_timer=False)
    qtbot.addWidget(window)
    window.tick()
    assert backend.snapshot.connected
    commands.clear()
    with monkeypatch.context() as patch:
        patch.setattr(backend, "poll", failure)
        window.tick()
        assert not backend.machine_off().ok
        assert not backend.estop_reset().ok
        assert not commands
    window.tick()
    assert not backend.snapshot.connected
    assert "poll failed" in backend.snapshot.fault_reason
    assert window.ribbon.chip_link.text() == "NO LINK"
