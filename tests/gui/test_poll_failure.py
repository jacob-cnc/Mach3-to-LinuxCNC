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


@pytest.mark.parametrize("page", ["ribbon", "diagnostics"])
def test_paint_failure_requires_fresh_ack_and_drops_start(win, clock, monkeypatch, page):
    make_ready(win, clock)
    b = win.backend
    before = list(b.command_log)
    generation = win.gate.generation
    win.run._confirm_key = object()
    with monkeypatch.context() as patch:
        patch.setattr(getattr(win, page), "update_snapshot", lambda s: failure())
        win.tick()
        assert win._last_request_seen is None and not win.tabs.isEnabled()
        assert not win.display_warning.isHidden() and not win.restore_display.isEnabled()
        assert win.ribbon.btn_estop.isEnabled() and not win.ribbon.btn_power.isEnabled()
        assert win.gate.generation > generation and win.run._confirm_key is False
    win.run._confirm_key = None
    win.tick()
    assert win.restore_display.isEnabled() and not win.tabs.isEnabled()
    win.restore_display.click()
    b.inject_stale(True)
    win.tick()
    assert not win.tabs.isEnabled()
    b.inject_stale(False)
    win.tick()
    assert not win.tabs.isEnabled()
    b._start_request += 1
    win.restore_display.click()
    win.tick()
    assert win.tabs.isEnabled() and win.display_warning.isHidden()
    assert win._last_request_seen == b.snapshot.pending_start_request
    assert list(b.command_log) == before


def test_display_failure_during_mock_cycle_keeps_abort(win, clock, monkeypatch):
    from machine.cycle import ProgramState
    from tests.gui.test_main_window import EXAMPLE
    make_ready(win, clock)
    b = win.backend
    assert b.mdi("G0 X2 Y2 Z-1").ok
    step(win, clock, 8.0)
    for axis in range(3):
        assert b.touch_off(axis, 0.0).ok
    assert win.edit.open_file(EXAMPLE)
    assert win.edit.load_to_controller().ok
    b.panel_buttons(start=True)
    step(win, clock, 0.1)
    b.panel_buttons(start=False)
    before = len(b.command_log)
    monkeypatch.setattr(win.manual, "update_snapshot", lambda s: failure())
    win.tick()
    assert b.snapshot.program_state is ProgramState.RUNNING
    assert len(b.command_log) == before
    assert not win.display_abort.isHidden() and win.display_abort.isEnabled()
    win.display_abort.click()
    step(win, clock, 0.5)
    assert b.snapshot.program_state is not ProgramState.RUNNING
    assert [r.command for _, r, _ in list(b.command_log)[before:]] == ["abort"]
