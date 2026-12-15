"""P8.7 panel counter recovery at the GUI boundary."""
from dataclasses import replace

import pytest

from gui.main_window import MainWindow
from machine.interface import Freshness
from machine.mock_backend import MockBackend
from tests.gui.test_main_window import make_ready


@pytest.mark.parametrize("event", ["reset", "jump", "lost", "stale", "attach"])
def test_new_baseline_never_dispatches_and_next_edge_is_seen(qtbot, clock, event):
    win = MainWindow(MockBackend(clock=clock), start_timer=False)
    qtbot.addWidget(win)
    make_ready(win, clock)
    snapshot = win.backend.snapshot
    win._last_request_seen = 8
    messages = []
    win.show_message = lambda text, *args: messages.append(text)
    if event == "attach":
        win._last_request_seen = None
    if event in ("lost", "stale"):
        win._handle_start_request(replace(snapshot, connected=event != "lost",
                                          freshness=Freshness.STALE, pending_start_request=8))
    baseline = 2 if event == "reset" else 13 if event == "jump" else 9
    win._handle_start_request(replace(snapshot, pending_start_request=baseline))
    assert not messages
    # No program is loaded. A fresh press must reach validation exactly once.
    for _ in range(2):
        win._handle_start_request(replace(snapshot, pending_start_request=baseline + 1))
    assert len(messages) == 1 and "no program loaded" in messages[0]
    assert not any(r.command == "run_program" for _, r, _ in win.backend.command_log)
