"""The Start caption tracks link failures without granting motion permission."""
import pytest

from tests.gui.test_main_window import make_ready, step, win  # noqa: F401


@pytest.mark.parametrize("failure", ["stale", "disconnect", "both"])
def test_link_caption_recovery(win, clock, failure):
    make_ready(win, clock)
    b = win.backend
    label = win.manual.lbl_start_gate
    win.manual.set_start_gate_text("Started from line one")
    before = list(b.command_log)
    if failure != "disconnect":
        b.inject_stale(True)
        step(win, clock, 0.1)
        assert "Commands locked" in label.text() and "stale" in label.text().lower()
    if failure != "stale":
        b.disconnect()
        step(win, clock, 0.1)
        assert "Commands locked" in label.text()
        b.reconnect()
    b.inject_stale(False)
    step(win, clock, 0.1)
    assert "Commands locked" not in label.text()
    assert "Started from line one" not in label.text()
    win.manual.set_start_gate_text("Start refused: test")
    step(win, clock, 0.1)
    assert label.text() == "Start refused: test"
    assert b.command_log == before
