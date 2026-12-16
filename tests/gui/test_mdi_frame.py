"""Exercise the same Manual entry and history used by the operator."""
import pytest

from tests.gui.test_main_window import make_ready, step, win  # noqa: F401


@pytest.mark.parametrize("literal", [
    "G55 G21 G1 X25.4 I1",
    "G55 G43 H1 M6",
    "G55 G43 H1 G2 X1",
    "G55 G43 H99 G2 X1",
    "G55 G49 G0 G1 X1",
])
def test_refused_mdi_preserves_frame(win, clock, literal):
    make_ready(win, clock)
    b = win.backend
    assert b.set_work_offset("G55", {0: .5, 1: .75}).ok
    if "G49" in literal:
        assert b.mdi("G43 H1").ok
    step(win, clock, .1)
    before = b.snapshot
    line = win.manual.mdi_line
    line.setText(literal)
    win.ribbon.btn_mm.click()
    assert line.text() == literal
    count = len(b.command_log)
    line.returnPressed.emit()
    step(win, clock, .3)
    assert len(b.command_log) == count + 1
    _, result, args = b.command_log[-1]
    assert result.command == "mdi" and not result.ok and args == literal
    assert line.text() == literal and win.manual.mdi_history.count() == 0
    after = b.snapshot
    assert after.active_wcs == before.active_wcs
    assert after.offsets == before.offsets
    assert after.axes == before.axes
    assert after.program_units == before.program_units
    log = win.diagnostics.log
    assert not any("length 0" in log.item(i, 4).text() for i in range(log.rowCount()))


@pytest.mark.parametrize("metric", [True, False])
def test_literal_mdi_uses_new_frame_once(win, clock, metric):
    make_ready(win, clock)
    b = win.backend
    assert b.set_work_offset("G55", {0: .5, 1: .75}).ok
    step(win, clock, .1)
    literal = "G21 G55 G43 H1 G0 X25.4" if metric else "G20 G55 G43 H1 G0 X1"
    line = win.manual.mdi_line
    line.setText(literal)
    count = len(b.command_log)
    win.ribbon.btn_mm.click()
    if metric:
        win.ribbon.btn_in.click()
    line.returnPressed.emit()
    step(win, clock, 4.)
    assert len(b.command_log) == count + 1
    _, result, args = b.command_log[-1]
    assert result.ok and args == literal == win.manual.mdi_history.item(0).text()
    snap = b.snapshot
    assert snap.program_units == literal[:3] and snap.active_wcs == "G55"
    assert snap.offsets.tool_length_in == 1.
    assert [a.machine_in for a in snap.axes] == pytest.approx([1.5, 0., 0.])
    assert [a.work_in for a in snap.axes] == pytest.approx([1., -.75, -1.])
