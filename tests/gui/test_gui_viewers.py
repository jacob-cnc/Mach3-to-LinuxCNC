"""Manual position viewer and Diagnostics waveform panel (view only)."""

import dataclasses
from math import isnan

import pytest
import pyqtgraph as pg

from gui.components.position_view import PositionView, travel_limits_in
from gui.main_window import MainWindow
from gui.setup.waveforms import (
    LIVE_CANDIDATE_INI, TraceBuffer, WaveformPanel, ferror_limits, read_joint_gains,
)
from gui.unit_state import UnitState
from machine import constants as C
from machine.interface import AxisState, Freshness, HalPin, MachineSnapshot, OperatingMode
from machine.mock_backend import MockBackend
from machine.units import DisplayUnits


@pytest.fixture
def win(qtbot, clock):
    w = MainWindow(MockBackend(clock=clock), start_timer=False)
    qtbot.addWidget(w)
    return w


def step(win, clock, seconds, dt=0.05):
    for _ in range(int(round(seconds / dt))):
        clock.advance(dt)
        win.tick()


def snap(seq, pos=(1.0, 2.0, -0.5), mode=OperatingMode.SIM, fresh=True, **axis):
    axes = tuple(AxisState(machine_in=p, work_in=p - 0.25, homed=True, **axis) for p in pos)
    return MachineSnapshot(mode=mode, sequence=seq, timestamp=seq * 0.05, connected=True,
                           freshness=Freshness.FRESH if fresh else Freshness.STALE, axes=axes)


def test_offline_envelope_is_the_mock_travel(win):
    assert travel_limits_in(win.backend) == C.TRAVEL_IN
    view = win.manual.position_view
    assert view.envelope() == (C.TRAVEL_IN[0], C.TRAVEL_IN[1])     # XY default
    view.plane.setCurrentText("YZ")
    assert view.envelope() == (C.TRAVEL_IN[1], C.TRAVEL_IN[2])


def test_metric_ini_draws_no_envelope():
    class Ini:
        linear_units, limits = "mm", ((0, 400), (0, 300), (-80, 0))

    class Backend:
        mode = OperatingMode.LIVE

        def controller_files(self):
            return Ini()
    assert travel_limits_in(Backend()) == ()


def test_jogging_draws_a_trail_and_dot(win, clock):
    b = win.backend
    assert b.estop_reset().ok and b.machine_on().ok and b.home_all().ok
    step(win, clock, 1.5)
    view = win.manual.position_view
    view.clear_trail()
    assert b.mdi("G0 X2 Y1").ok
    step(win, clock, 6.0)
    pts = view.trail_points()
    assert len(pts) > 2 and pts[-1][:2] == pytest.approx((2.0, 1.0))
    xs, _ = view._dot_item.getData()
    assert len(xs) == 1


def test_stale_snapshot_hides_dot_and_keeps_units(qtbot):
    units = UnitState()
    view = PositionView(units, lambda: C.TRAVEL_IN)
    qtbot.addWidget(view)
    view.update_snapshot(snap(1))
    assert view._dot_item.getData()[0][0] == pytest.approx(1.0)
    units.set_units(DisplayUnits.MM)
    assert view._dot_item.getData()[0][0] == pytest.approx(25.4)
    view.update_snapshot(snap(2, fresh=False))
    assert len(view._dot_item.getData()[0]) == 0
    assert "No current position" in view.note.text()


def test_trace_buffer_window_peak_and_gap():
    buf = TraceBuffer(maxlen=100)
    for i in range(10):
        buf.add(i * 0.5, {"x-ferr": 0.001 * (i - 5)})
    ts, vs = buf.window("x-ferr", 2.0)
    assert ts[0] == pytest.approx(-2.0) and ts[-1] == 0
    assert buf.peak("x-ferr", 100) == pytest.approx(0.005)
    buf.gap(5.0)
    buf.gap(5.5)                     # a second gap adds nothing
    assert len(buf.t) == 11 and isnan(buf.ch["x-ferr"][-1])


def test_live_candidate_gains_keep_tbd_and_parse_ferror():
    gains = read_joint_gains(LIVE_CANDIDATE_INI)
    assert set(gains) == {0, 1, 2}
    assert gains[0]["P"] == "TBD"
    assert ferror_limits(gains, 0) == (0.05, 0.01)
    assert read_joint_gains("/nonexistent.ini") == {}


def test_waveforms_record_controller_error_and_pins(qtbot):
    panel = WaveformPanel(UnitState())
    qtbot.addWidget(panel)
    panel.show()
    pins = (HalPin("x-pos-cmd", "FLOAT", "IN", True, 3.0),
            HalPin("x-pos-fb", "FLOAT", "IN", True, 2.999))
    for i in range(1, 6):
        s = dataclasses.replace(snap(i, following_error_in=0.0004 * i,
                                     following_peak_in=0.003), hal_pins=pins)
        panel.update_snapshot(s)
    panel.update_snapshot(snap(5))   # repeated sequence is ignored
    assert len(panel.buffer.t) == 5
    assert panel.buffer.peak("x-ferr", 60) == pytest.approx(0.002)
    assert panel.buffer.ch["x-pos-fb"][-1] == pytest.approx(2.999)
    assert "controller peak 0.00300" in panel.peaks.text()
    assert "LinuxCNC joint status" in panel.source_note.text()


def test_freeze_holds_the_picture_but_keeps_recording(qtbot):
    panel = WaveformPanel(UnitState())
    qtbot.addWidget(panel)
    panel.show()
    panel.update_snapshot(snap(1, following_error_in=0.001))
    panel.btn_freeze.click()
    drawn = len(panel.err_curves[0].getData()[0])
    for i in range(2, 6):
        panel.update_snapshot(snap(i, following_error_in=0.001))
    assert len(panel.err_curves[0].getData()[0]) == drawn
    assert len(panel.buffer.t) == 5
    panel.btn_freeze.click()
    assert len(panel.err_curves[0].getData()[0]) == 5


def test_offline_error_is_labelled_synthetic(win, clock):
    step(win, clock, 0.5)
    assert "SYNTHETIC" in win.diagnostics.waveforms.source_note.text()
    assert win.diagnostics.pages.count() == 2


def test_waveform_page_has_no_editable_gain(win):
    gains = win.diagnostics.waveforms.gains
    assert gains.editTriggers() == gains.NoEditTriggers


def test_view_refits_on_resize_until_operator_zooms(qtbot):
    view = PositionView(UnitState(), lambda: C.TRAVEL_IN)
    qtbot.addWidget(view)
    view.resize(300, 300)
    view.show()
    view.resize(700, 900)
    assert view.auto_fit
    (x0, x1), _ = view.plot.getViewBox().viewRange()
    assert x0 <= 0.0 and x1 >= 15.5 and (x1 - x0) < 15.5 * 1.2
    view._manual_range()
    assert not view.auto_fit
    view.btn_fit.click()
    assert view.auto_fit


def _hover_at(plot, x, y):
    vb = plot.getViewBox()
    scene = vb.mapViewToScene(pg.Point(x, y))
    plot.hover.on_moved(scene)
    assert not plot.hover.label.isVisible()      # only after the cursor rests
    plot.hover.timer.stop()
    plot.hover.show_label()
    return plot.hover


def test_every_graph_shows_hover_coordinates(win, clock):
    import pyqtgraph  # noqa: F401
    win.resize(1920, 1080)
    win.show()
    step(win, clock, 0.2)
    view = win.manual.position_view
    view.fit()
    h = _hover_at(view.plot, 3.0, 2.0)
    assert h.label.isVisible() and h.label.text().startswith("X 3.0000  Y 2.0000 in")
    win.units.set_units(DisplayUnits.MM)
    h = _hover_at(view.plot, 76.2, 50.8)
    assert h.label.text() == "X 76.200  Y 50.800 mm"
    win.units.set_units(DisplayUnits.INCH)
    preview = win.edit.preview if hasattr(win.edit, "preview") else win.run.preview
    for plot in (win.run.preview.plot, win.diagnostics.waveforms.err_plot,
                 win.diagnostics.waveforms.pos_plot, preview.plot):
        assert hasattr(plot, "hover"), plot
    plot = win.run.preview.plot
    plot.getViewBox().setRange(xRange=(0, 2), yRange=(0, 2), padding=0)
    win.run.preview.redraw()                 # clear() drops items: crosshair comes back
    h = _hover_at(plot, 1.0, 0.5)
    assert h.vline.scene() is not None and "work" in h.label.text()
    h.hide()
    assert not h.label.isVisible()


def test_hover_label_waits_two_seconds_still(qtbot):
    from gui.components.hover_readout import HOVER_DELAY_MS
    view = PositionView(UnitState(), lambda: C.TRAVEL_IN)
    qtbot.addWidget(view)
    view.resize(600, 600)
    view.show()
    h = view.plot.hover
    vb = view.plot.getViewBox()
    h.on_moved(vb.mapViewToScene(pg.Point(3.0, 2.0)))
    assert HOVER_DELAY_MS == 2000 and h.timer.isActive() and h.vline.isVisible()
    assert not h.label.isVisible()
    qtbot.waitUntil(h.label.isVisible, timeout=3000)
    h.on_moved(vb.mapViewToScene(pg.Point(4.0, 2.0)))     # moving hides it again
    assert not h.label.isVisible() and h.timer.isActive()


def test_isometric_projection_directions():
    from gui.components.views import ISO, box_edges, project
    assert project(ISO, (0, 0, 0)) == (0, 0)
    u, v = project(ISO, (1, 0, 0))
    assert u > 0 and v > 0                    # +X right and up
    u, v = project(ISO, (0, 1, 0))
    assert u < 0 and v > 0                    # +Y left and up
    assert project(ISO, (0, 0, 1)) == (0, 1)  # +Z straight up
    us, _ = box_edges(ISO, ((0, 1), (0, 1), (0, 1)))
    assert len(us) == 12 * 3                  # 12 edges, NaN separated


def test_isometric_view_in_manual_and_previews(win, clock):
    from gui.components.views import ISO
    b = win.backend
    assert b.estop_reset().ok and b.machine_on().ok and b.home_all().ok
    step(win, clock, 1.5)
    view = win.manual.position_view
    view.plane.setCurrentText(ISO)
    assert view._env_item is not None and len(view._triad) == 6
    xs, ys = view._dot_item.getData()
    assert len(xs) == 1 and len(view._drop_item.getData()[0]) == 2
    assert not view.plot.getPlotItem().getAxis("bottom").isVisible()
    assert view._hover_text(1.0, 1.0) == ""      # no single 3D point under the cursor
    view.plane.setCurrentText("XY")
    assert view.plot.getPlotItem().getAxis("bottom").isVisible()
    drop = view._drop_item.getData()[0]
    assert drop is None or len(drop) == 0
    for preview in (win.run.preview, win.edit.preview):
        preview.set_segments([("feed", [(0, 0, 0), (1, 0, -0.1)])])
        preview.plane.setCurrentText(ISO)
        assert preview._hover_text(0.5, 0.5) == ""
        preview.set_tool((0.5, 0.0, 0.0))
        assert len(preview._tool_item.getData()[0]) == 1


def test_compound_section_routes_and_draws_the_path(win, clock):
    b = win.backend
    assert b.estop_reset().ok and b.machine_on().ok and b.home_all().ok
    step(win, clock, 1.5)
    sec = win.manual.sec_compound
    sec.set_collapsed(False)
    sec.angle.setValue(45.0)
    assert sec.btn_on.isEnabled(), sec.btn_on.toolTip()
    sec.btn_on.click()
    step(win, clock, 0.2)
    assert sec.jog.state == "active" and "Compound ON" in sec.btn_on.text()
    assert len(win.manual.position_view._overlay) == 2
    b.panel_turn(0, 30)
    step(win, clock, 2.0)
    s = b.snapshot
    assert s.axes[0].machine_in > 0 and s.axes[0].machine_in == pytest.approx(s.axes[1].machine_in, abs=0.002)
    sec.mode.setCurrentIndex(1)                # switching to arc restarts from here
    step(win, clock, 0.2)
    assert sec.jog.state == "active" and sec.jog.engine.mode == "arc"
    assert len(win.manual.position_view._overlay) > 10
    n1 = len(win.manual.position_view._overlay)
    sec.quarters.setCurrentIndex(3)            # full circle (Jacob 23:07Z)
    step(win, clock, 0.2)
    assert sec.jog.state == "active" and sec.jog.engine.arc.quarters == 4
    assert len(win.manual.position_view._overlay) > 3 * n1
    assert sec.dial.quarters == 4 and not sec.quarters.isHidden()
    sec.btn_on.click()
    step(win, clock, 0.1)
    assert sec.jog.state == "off" and win.manual.position_view._overlay == []


def test_compound_refused_in_velocity_mode(win, clock):
    from machine.jog import JogMode
    b = win.backend
    assert b.estop_reset().ok and b.machine_on().ok and b.home_all().ok
    step(win, clock, 1.5)
    b.set_jog_mode(JogMode.VELOCITY)
    step(win, clock, 0.2)
    sec = win.manual.sec_compound
    assert not sec.btn_on.isEnabled() and "Incremental" in sec.btn_on.toolTip()


def test_compound_flags_the_operator_when_the_knob_is_too_high(win, clock, monkeypatch):
    """Jacob 2026-12-16 22:44Z. The real machine allows throws 1-3; here the
    limit is lowered to 1 so the mock's throw 2 stands in for throw 4."""
    import gui.manual.compound_section as cs
    import machine.compound as mc
    monkeypatch.setattr(cs, "max_throw_for", lambda _b: 1)
    monkeypatch.setattr(mc, "max_throw_for", lambda _b: 1)
    b = win.backend
    assert b.estop_reset().ok and b.machine_on().ok and b.home_all().ok
    b.panel_set_knob(2)
    step(win, clock, 1.5)
    sec = win.manual.sec_compound
    sec.set_collapsed(False)
    msgs = []
    sec.message.connect(lambda text, _lvl: msgs.append(text))
    assert sec.knob_flag.isHidden()                 # no flag until compound is asked for
    assert sec.btn_on.isEnabled()                   # press still possible, to get the prompt
    sec.btn_on.click()
    step(win, clock, 0.2)
    assert sec.jog.state == "off" and not sec.knob_flag.isHidden()
    assert "throw 1-1" in sec.knob_flag.text() and any("jog knob" in m for m in msgs)
    b.panel_set_knob(1)                             # operator corrects the knob
    step(win, clock, 0.5)
    assert sec.knob_flag.isHidden()
    sec.btn_on.click()
    step(win, clock, 0.2)
    assert sec.jog.state == "active"
    b.panel_set_knob(2)                             # turned up mid-session
    step(win, clock, 0.5)
    assert sec.jog.state == "off" and not sec.knob_flag.isHidden()


def test_tool_view_follows_the_editor(win, clock):
    """Jacob 2026-12-16 23:45Z: a tool drawing on the Tools tab."""
    tt = win.tools
    step(win, clock, 0.5)
    view = tt.tool_view
    assert view.number == tt.spin_number.value()
    tt.combo_type.setCurrentIndex(tt.combo_type.findData("ball"))
    assert view.shape.kind == "ball"
    tt.entry_dia.set_value_in(0.125)
    tt.entry_dia.committed.emit(0.125)
    assert view.shape.diameter_in == pytest.approx(0.125)
    tt.spin_number.setValue(42)                 # a new tool: no size yet
    assert view.number == 42 and view.notes()
    view.grab()                                  # paints without error
