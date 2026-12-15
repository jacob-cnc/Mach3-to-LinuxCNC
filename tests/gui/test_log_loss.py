"""A failed observer cannot hide the result of a completed backend request."""
import pytest

from gui.setup.diagnostics_tab import DiagnosticsTab
from machine.interface import CommandStatus
from machine.mock_backend import MockBackend


def fail(*args):
    raise RuntimeError("injected display failure")


@pytest.mark.parametrize("status", list(CommandStatus))
def test_observer_failure_leaves_result_and_other_observers_intact(clock, status, caplog):
    backend = MockBackend(clock=clock)
    observed = []
    backend.add_log_listener(fail)
    backend.add_log_listener(lambda result, detail: observed.append((result, detail)))
    calls = []

    def act():
        calls.append(1)
        if status is CommandStatus.TIMED_OUT:
            raise TimeoutError("reply missing")
        if status is CommandStatus.REJECTED:
            return "declined"

    result = backend._run("test", "private draft", "", act)
    assert result.status is status
    assert calls == [1]
    assert observed == [(result, "private draft")]
    assert len(backend.command_log) == 1
    assert backend.command_log[0][1] is result
    assert result.request_id in caplog.text
    assert "private draft" not in caplog.text


@pytest.mark.parametrize("kind", ["request", "controller"])
def test_failed_row_is_visible_and_later_rows_still_work(qtbot, clock, monkeypatch, kind):
    backend = MockBackend(clock=clock)
    tab = DiagnosticsTab()
    qtbot.addWidget(tab)
    backend.add_log_listener(tab.add_command)
    initial = backend.machine_on()
    assert not initial.ok
    with monkeypatch.context() as patch:
        patch.setattr(tab.log, "setItem", fail)
        if kind == "request":
            response = backend.estop_reset()
            assert response.ok
        else:
            backend._msg("independent event")
            tab.update_snapshot(backend.poll())
    assert tab.log.rowCount() == 1
    assert tab.log.item(0, 1).text() == initial.request_id
    assert not tab.log_warning.isHidden()
    assert "incomplete" in tab.log_warning.text().lower()
    if kind == "request":
        assert response.request_id in tab.log_warning.text()
    else:
        assert "controller" in tab.log_warning.text()
    subsequent = backend.machine_on()
    assert tab.log.rowCount() == 2
    assert tab.log.item(1, 1).text() == subsequent.request_id
    assert not tab.log_warning.isHidden()
