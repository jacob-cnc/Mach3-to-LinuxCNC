"""Probing tab against the offline mock: Z surface with the work probe.

The mock models the part as the machine Z (gauge line) at which the probe
touches (``sim_surface_z``); SIM test 31 runs the same cycle in LinuxCNC.
"""

import pytest

from machine.units import DisplayUnits
from gui.probing.probing_tab import ProbingTab
from machine.interface import CommandResult, CommandStatus, ToolEntry
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401

PROBE_LEN = 2.5
SURFACE = -1.2


def ready_probe(win, clock, z=-0.5):
    b = win.backend
    make_ready(win, clock)
    win.sim_panel.chk["I12"].setChecked(True)
    b.sim_surface_z = SURFACE
    assert b.set_tool(ToolEntry(99, PROBE_LEN, 0.157, "work probe")).ok
    assert b.change_tool(99).ok
    step(win, clock, 0.05)
    assert b.confirm_tool_change(99).ok
    assert b.mdi(f"G53 G0 Z{z}").ok
    step(win, clock, 4.0)
    win.tabs.setCurrentWidget(win.probing)
    step(win, clock, 0.05)
    return win.probing


def settle(win, clock, limit=60.0):
    t = 0.0
    step(win, clock, 0.1)
    while not win.backend.snapshot.at_rest and t < limit:
        step(win, clock, 0.25)
        t += 0.25


def run_cycle(win, clock, limit=60.0):
    t = 0.0
    step(win, clock, 0.1)
    while win.backend.snapshot.probe_busy and t < limit:
        step(win, clock, 0.25)
        t += 0.25
    step(win, clock, 0.05)


def test_probing_is_a_real_tab(win):
    assert isinstance(win.probing, ProbingTab)
    assert win.tabs.tabText(win.tabs.indexOf(win.probing)) == "Probing"


def test_refused_without_device_or_probe_tool(win, clock):
    make_ready(win, clock)
    step(win, clock, 0.05)
    p = win.probing
    assert not p.btn_probe.isEnabled() and "no work probe" in p.chip_ready.text()
    win.sim_panel.chk["I12"].setChecked(True)
    step(win, clock, 0.05)
    assert "load the work probe (T99)" in p.chip_ready.text()


def test_measures_then_apply_sets_the_work_offset(win, clock):
    p = ready_probe(win, clock)
    assert p.btn_probe.isEnabled(), p.chip_ready.text()
    assert p.start_probe().ok
    run_cycle(win, clock)
    m = p.measurement
    assert m is not None and m.trip == pytest.approx(SURFACE, abs=1e-9)
    s = win.backend.snapshot
    assert s.axes[2].machine_in == pytest.approx(SURFACE + 0.10)   # retracted
    assert s.offsets.wcs[0][2] == pytest.approx(0.0)               # nothing written yet
    assert p.proposed() == pytest.approx(SURFACE - PROBE_LEN)
    assert "Apply" in p.chip_result.text() and p.btn_apply.isEnabled()
    assert p.apply().ok
    step(win, clock, 0.1)
    s = win.backend.snapshot
    assert s.offsets.wcs[0][2] == pytest.approx(SURFACE - PROBE_LEN)
    assert s.axes[2].work_in == pytest.approx(0.10)                # surface reads 0
    assert not p.btn_apply.isEnabled()                             # one measurement, one apply


def test_surface_value_shifts_the_proposal(win, clock):
    p = ready_probe(win, clock)
    p.surface.set_value_in(0.75)
    p.start_probe()
    run_cycle(win, clock)
    assert p.proposed() == pytest.approx(SURFACE - PROBE_LEN - 0.75)


def test_no_contact_reports_and_offers_nothing(win, clock):
    p = ready_probe(win, clock)
    win.backend.sim_surface_z = -2.9                # below the 1 in search
    p.start_probe()
    run_cycle(win, clock)
    assert p.measurement is None
    assert "no contact within the search distance" in p.chip_result.text()
    assert not p.btn_apply.isEnabled()
    assert win.backend.snapshot.axes[2].machine_in == pytest.approx(-1.5)


def test_contact_before_start_blocks(win, clock):
    p = ready_probe(win, clock)
    win.backend.sim_surface_z = -0.4               # already touching at Z -0.5
    step(win, clock, 0.05)
    assert "already reads contact" in p.chip_ready.text()
    assert not p.btn_probe.isEnabled()
    assert win.probing.device_chips["I12"].text() == "contact"


def test_tool_length_change_after_measuring_refuses_apply(win, clock):
    p = ready_probe(win, clock)
    p.start_probe()
    run_cycle(win, clock)
    assert p.measurement is not None
    assert win.backend.set_tool(ToolEntry(99, 2.6, 0.157, "work probe")).ok
    assert win.backend.mdi("G43 H99").ok
    step(win, clock, 0.1)
    assert "probe again" in p.apply_block_reason(win.backend.snapshot)
    assert not p.btn_apply.isEnabled()
    assert p.apply() is None


def test_abort_mid_cycle_measures_nothing(win, clock):
    p = ready_probe(win, clock)
    p.start_probe()
    step(win, clock, 0.5)
    assert win.backend.snapshot.probe_busy
    assert not win.backend.mdi("G0 X1").ok         # nothing else runs meanwhile
    assert win.backend.abort().ok
    run_cycle(win, clock)
    assert p.measurement is None and "aborted" in p.chip_result.text()


def test_settings_follow_display_units(win, clock):
    from machine.units import DisplayUnits
    p = ready_probe(win, clock)
    win.units.set_units(DisplayUnits.MM)
    e = p.entries["search_in"]
    e.edit.setText("12.7")
    e.edit.setModified(True)
    assert p.settings().search_in == pytest.approx(0.5)


@pytest.mark.parametrize("kind, start, expect_edge", [
    ("x_plus", (1.0, 3.0), 2.0), ("x_minus", (5.0, 3.0), 4.0),
    ("y_plus", (3.0, 1.0), 2.0), ("y_minus", (3.0, 5.0), 4.0)])
def test_edges_measure_and_apply(win, clock, kind, start, expect_edge):
    """Block from X2..4, Y2..4 (part edges), top at machine Z -1.0; tip D 0.2.
    The model is grown by the tip radius, so contact is at edge -/+ 0.1."""
    p = ready_probe(win, clock, z=-0.5)
    b = win.backend
    assert b.set_tool(ToolEntry(99, PROBE_LEN, 0.2, "work probe")).ok
    b.sim_surface_z = None
    b.sim_block = (1.9, 4.1, 1.9, 4.1, -1.0)
    assert b.mdi(f"G53 G0 X{start[0]} Y{start[1]}").ok
    settle(win, clock)
    assert b.mdi("G53 G0 Z-1.2").ok                  # tip below the top, beside the part
    settle(win, clock)
    p.set_cycle(kind)
    p.surface.set_value_in(0.0)
    assert p.btn_probe.text().startswith("Probe ") and "edge" in p.btn_probe.text()
    assert p.start_probe().ok
    run_cycle(win, clock)
    m = p.measurement
    assert m is not None, p.chip_result.text()
    axis = "xy".index(kind[0])
    assert m.reading_now() + m.g5x == pytest.approx(expect_edge, abs=1e-9)
    assert p.apply().ok
    step(win, clock, 0.1)
    s = b.snapshot
    assert s.offsets.wcs[0][axis] == pytest.approx(expect_edge, abs=1e-9)
    assert p.result_captions[3].text() == f"Proposed work offset {'XY'[axis]}"


# ---------------------------------------------------------------- tool setter
def ready_setter(win, clock, length_true=1.25, table=1.0):
    b = win.backend
    make_ready(win, clock)
    win.sim_panel.chk["I13"].setChecked(True)
    assert b.set_tool(ToolEntry(1, table, 0.25, "end mill")).ok
    assert b.change_tool(1).ok
    step(win, clock, 0.05)
    assert b.confirm_tool_change(1).ok
    from machine import constants as C
    b.sim_setter_z = C.SETTER_ZERO_Z + length_true     # where this tool's tip trips
    win.tabs.setCurrentWidget(win.probing)
    step(win, clock, 0.05)
    return win.probing


def test_tool_length_is_measured_and_applied(win, clock):
    p = ready_setter(win, clock)
    assert p.btn_measure_tool.isEnabled(), p.chip_tool_ready.text()
    assert p.btn_measure_tool.text() == "Measure T1"
    assert p.start_tool().ok
    run_cycle(win, clock, limit=120.0)
    assert p.tool_measurement is not None, p.chip_tool_result.text()
    n, length, table = p.tool_measurement
    assert (n, table) == (1, 1.0) and length == pytest.approx(1.25, abs=1e-9)
    s = win.backend.snapshot
    assert s.axes[0].machine_in == pytest.approx(14.5)       # went over the setter
    assert s.axes[2].machine_in == pytest.approx(0.0)        # and back to the top
    assert next(t for t in s.tools if t.number == 1).z_offset_in == pytest.approx(1.0)
    assert p.apply_tool().ok
    step(win, clock, 0.1)
    s = win.backend.snapshot
    assert next(t for t in s.tools if t.number == 1).z_offset_in == pytest.approx(1.25)
    assert s.offsets.tool_length_in == pytest.approx(1.25)   # G43 re-applied
    win.units.set_units(DisplayUnits.MM)
    step(win, clock, 0.05)
    assert "1.2500 in" in p.chip_tool_result.text()


def test_tool_measure_refusals(win, clock):
    p = ready_setter(win, clock)
    assert win.backend.spindle(1, 10000).ok
    step(win, clock, 0.05)
    assert "spindle is commanded on" in p.chip_tool_ready.text()
    assert not p.btn_measure_tool.isEnabled()
    assert win.backend.spindle(0, 0).ok
    win.backend.sim_setter_z = 0.5                  # setter reads contact already
    step(win, clock, 0.05)
    assert "tool setter (I13) already reads contact" in p.chip_tool_ready.text()


def test_tool_miss_reports_and_returns_to_top(win, clock):
    p = ready_setter(win, clock, length_true=0.5)  # trips below the 2.6 in search
    p.start_tool()
    run_cycle(win, clock, limit=120.0)
    settle(win, clock)
    assert p.tool_measurement is None
    assert "Tool setter: no contact" in p.chip_tool_result.text()
    assert win.backend.snapshot.axes[2].machine_in == pytest.approx(0.0)


def test_tool_change_after_measuring_refuses_apply(win, clock):
    p = ready_setter(win, clock)
    p.start_tool()
    run_cycle(win, clock, limit=120.0)
    b = win.backend
    assert b.set_tool(ToolEntry(2, 1.5, 0.125)).ok
    assert b.change_tool(2).ok
    step(win, clock, 0.05)
    assert b.confirm_tool_change(2).ok
    step(win, clock, 0.05)
    assert "no longer in the spindle" in p.apply_tool_block_reason(b.snapshot)
    assert p.apply_tool() is None


@pytest.mark.parametrize("edit_y", [False, True])
def test_bore_centre_measures_and_applies_both_axes(win, clock, edit_y):
    """Mock bore: tip-centre circle at machine (5.0, 4.3), r 0.9 (bore D 2.0 with
    a 0.2 tip). Start off-centre; the centre and diameter come out exact."""
    p = ready_probe(win, clock, z=-0.5)
    b = win.backend
    assert b.set_tool(ToolEntry(99, PROBE_LEN, 0.2, "work probe")).ok
    b.sim_surface_z = None
    assert b.mdi("G53 G0 X4.8 Y4.5").ok
    settle(win, clock)
    b.sim_bore = (5.0, 4.3, 0.9)
    step(win, clock, 0.05)
    p.set_cycle("bore")
    p.entries["search_in"].set_value_in(1.5)       # reaches the far wall from off-centre
    assert p.btn_probe.text() == "Probe bore" and p.btn_probe.isEnabled(), \
        p.chip_ready.text()
    assert p.start_probe().ok
    run_cycle(win, clock, limit=200.0)
    m = p.measurement
    assert m is not None, p.chip_result.text()
    s = b.snapshot
    g = s.offsets.wcs[0]
    assert m.fit.centre_work[0] + g[0] == pytest.approx(5.0, abs=1e-9)
    assert m.fit.centre_work[1] + g[1] == pytest.approx(4.3, abs=1e-9)
    # X is probed first, 0.2 in off the Y centre: its "diameter" is a chord
    # (2*sqrt(0.9^2 - 0.2^2) + 0.2). Y is probed through the X centre: exact.
    assert m.fit.diameter_x == pytest.approx(2 * (0.81 - 0.04) ** 0.5 + 0.2, abs=1e-9)
    assert m.fit.diameter_y == pytest.approx(2.0, abs=1e-9)
    assert (s.axes[0].machine_in, s.axes[1].machine_in) == \
        (pytest.approx(5.0), pytest.approx(4.3))                # ends at the centre
    assert "Diameter" in p.result_captions[1].text()
    if edit_y:
        assert b.set_work_offset("G54", {1: 0.375}).ok
        step(win, clock, 0.1)
        assert p.apply() is None
        assert b.snapshot.offsets.wcs[0][:2] == (g[0], 0.375)
        return
    assert p.apply().ok
    step(win, clock, 0.1)
    w = b.snapshot.offsets.wcs[0]
    assert (w[0], w[1]) == (pytest.approx(5.0), pytest.approx(4.3))
    assert b.snapshot.axes[0].work_in == pytest.approx(0.0, abs=1e-9)


# -- R17 probe select ---------------------------------------------------------

def test_selection_is_latched_for_the_cycle_and_cleared_after(win, clock):
    p = ready_probe(win, clock)
    assert win.backend.snapshot.probe_select == 0
    assert p.start_probe().ok
    step(win, clock, 0.1)
    assert win.backend.snapshot.probe_select == 1
    run_cycle(win, clock)
    assert win.backend.snapshot.probe_select == 0
    assert p.measurement is not None


def test_setter_contact_during_a_work_cycle_aborts_and_measures_nothing(win, clock):
    p = ready_probe(win, clock)
    win.sim_panel.chk["I13"].setChecked(True)
    step(win, clock, 0.05)
    assert p.start_probe().ok
    step(win, clock, 0.5)                                   # searching down
    assert win.backend.snapshot.probe_busy
    z_before = win.backend.snapshot.axes[2].machine_in
    win.backend.sim_stray.add("I13")                        # setter bumped
    run_cycle(win, clock)
    s = win.backend.snapshot
    assert not s.probe_busy and s.probe_select == 0
    assert s.probe_result is not None and not s.probe_result.ok
    assert "Tool setter (I13) contact during a work-probe cycle" in s.probe_result.error
    assert s.axes[2].machine_in == pytest.approx(z_before, abs=0.05)   # stopped there
    assert s.offsets.wcs[0][2] == pytest.approx(0.0)
    assert p.measurement is None and not p.btn_apply.isEnabled()


def test_work_probe_contact_during_a_tool_cycle_aborts(win, clock):
    p = ready_setter(win, clock)
    win.sim_panel.chk["I12"].setChecked(True)
    step(win, clock, 0.05)
    assert p.start_tool().ok
    step(win, clock, 0.5)
    win.backend.sim_stray.add("I12")
    run_cycle(win, clock, limit=120.0)
    s = win.backend.snapshot
    assert not s.probe_result.ok and "Work probe (I12) contact" in s.probe_result.error
    assert s.probe_select == 0 and p.tool_measurement is None
    assert next(t for t in s.tools if t.number == 1).z_offset_in == pytest.approx(1.0)


def test_a_probe_that_does_not_release_measures_nothing(win, clock):
    p = ready_probe(win, clock)
    assert p.start_probe().ok
    step(win, clock, 0.1)
    win.backend.sim_surface_z = None                      # no part, but...
    win.backend.sim_stray.add("I12")                      # ...the probe reads contact
    run_cycle(win, clock)
    s = win.backend.snapshot
    assert not s.probe_result.ok and "did not release" in s.probe_result.error
    assert s.probe_select == 0 and p.measurement is None


# -- R18 setter calibration ---------------------------------------------------

def test_reference_tool_calibrates_the_setter_as_a_proposal_only(win, clock):
    from machine import constants as C
    p = ready_setter(win, clock, length_true=3.0, table=3.0)
    b = win.backend
    assert b.set_tool(ToolEntry(98, 3.0, 0.5, "setter reference")).ok
    assert b.change_tool(98).ok
    step(win, clock, 0.05)
    assert b.confirm_tool_change(98).ok
    b.sim_setter_z = -0.4                       # the setter really sits 0.1 in higher
    step(win, clock, 0.1)
    assert p.btn_measure_tool.text() == "Calibrate setter (T98)"
    assert p.btn_measure_tool.isEnabled(), p.chip_tool_ready.text()
    before = b.snapshot
    assert p.start_tool().ok
    run_cycle(win, clock, limit=120.0)
    trip, proposed, now = p.calibration
    assert trip == pytest.approx(-0.4) and proposed == pytest.approx(-3.4)
    assert now == pytest.approx(C.SETTER_ZERO_Z)
    assert "Proposal only" in p.chip_tool_result.text()
    assert p.ini_line() == "SETTER_ZERO_Z = -3.4000"
    assert p.copy_ini_line() == "SETTER_ZERO_Z = -3.4000"
    assert not p.btn_copy_ini.isHidden() and p.btn_apply_tool.isHidden()
    s = b.snapshot
    assert b.probe_config().setter_zero_z == pytest.approx(C.SETTER_ZERO_Z)   # unchanged
    assert [(t.number, t.z_offset_in) for t in s.tools] == \
        [(t.number, t.z_offset_in) for t in before.tools]
    assert s.offsets.wcs == before.offsets.wcs                            # work zero kept


def test_calibration_needs_the_reference_tool(win, clock):
    from machine.probing import SETTER_CAL, calibrate_block_reason
    p = ready_setter(win, clock)
    s = win.backend.snapshot
    assert p.btn_measure_tool.text() == "Measure T1"
    why = calibrate_block_reason(s, win.backend.mode, win.backend.probe_config(),
                                 p.settings())
    assert "load the reference tool (T98)" in why
    assert win.backend.probe_cycle(SETTER_CAL).status.value == "rejected"


# -- PR2 work probe calibration -------------------------------------------------

def _in_ring(win, clock, true_tip=0.157, table_tip=0.2, ring=1.0):
    """Mock ring gauge at machine (5.0, 4.3): tip-centre radius = (ID - tip) / 2."""
    p = ready_probe(win, clock, z=-0.5)
    b = win.backend
    assert b.set_tool(ToolEntry(99, PROBE_LEN, table_tip, "work probe")).ok
    b.sim_surface_z = None
    assert b.mdi("G53 G0 X4.95 Y4.33").ok                     # roughly central
    settle(win, clock)
    b.sim_bore = (5.0, 4.3, (ring - true_tip) / 2)
    p.entries["search_in"].set_value_in(0.8)
    p.cal.ring_id.set_value_in(ring)
    step(win, clock, 0.05)
    return p, b


def run_calibration(win, clock, limit=600.0):
    t = 0.0
    step(win, clock, 0.1)
    while (win.backend.snapshot.probe_busy or win.probing.cal._request) and t < limit:
        step(win, clock, 0.25)
        t += 0.25
    step(win, clock, 0.05)


def test_tip_calibration_on_a_ring_proposes_then_applies_the_diameter(win, clock):
    p, b = _in_ring(win, clock)
    cal = p.cal
    assert cal.btn_tip.isEnabled(), cal.tip_block_reason(b.snapshot)
    assert cal.start_tip().ok
    run_calibration(win, clock)
    assert cal.tip is not None, cal.chip.text()
    assert len(cal.tip.spans) == 3 and len(cal.tip.estimates) == 4
    assert cal.tip.proposed == pytest.approx(0.157, abs=1e-9)
    assert cal.tip.spread == pytest.approx(0.0, abs=1e-9)
    t99 = next(t for t in b.snapshot.tools if t.number == 99)
    assert t99.diameter_in == pytest.approx(0.2)                      # nothing written yet
    assert "Proposed tip diameter" in cal.caps[1].text()
    assert cal.btn_apply.isEnabled()
    assert cal.apply().ok
    step(win, clock, 0.1)
    t99 = next(t for t in b.snapshot.tools if t.number == 99)
    assert t99.diameter_in == pytest.approx(0.157) and t99.z_offset_in == pytest.approx(PROBE_LEN)
    assert cal.tip is None and "0.1570 in" in cal.chip.text()


def test_a_failed_pass_or_a_setup_change_discards_the_calibration(win, clock):
    p, b = _in_ring(win, clock)
    cal = p.cal
    assert cal.start_tip().ok
    step(win, clock, 1.0)
    assert b.abort().ok                                           # abort mid-sequence
    run_calibration(win, clock)
    assert cal.tip is None and "discarded" in cal.chip.text()
    assert not cal.btn_apply.isEnabled()
    assert cal.start_tip().ok
    run_calibration(win, clock)
    assert cal.tip is not None
    assert b.set_work_offset("G54", {0: 0.1}).ok                  # context change
    step(win, clock, 0.2)
    assert cal.tip is None and "changed" in cal.chip.text()
    assert cal.apply() is None


@pytest.mark.parametrize("reject", [False, True])
def test_length_calibration_on_a_known_plane(win, clock, monkeypatch, reject):
    p = ready_probe(win, clock, z=-0.5)
    b = win.backend
    assert b.set_work_offset("G54", {2: -3.0}).ok                 # G54 Z at machine -3
    step(win, clock, 0.1)
    true_len = 2.2                                                # trips at Z -0.55
    b.sim_surface_z = -3 + 0.25 + true_len                        # plane at work Z 0.25
    p.cal.plane.set_value_in(0.25)
    step(win, clock, 0.05)
    assert p.cal.start_length().ok
    run_calibration(win, clock)
    trip, plane, length = p.cal.length
    assert length == pytest.approx(true_len, abs=1e-9) and plane == 0.25
    assert next(t for t in b.snapshot.tools if t.number == 99).z_offset_in == \
        pytest.approx(PROBE_LEN)                                  # nothing written yet
    win.units.set_units(DisplayUnits.MM)
    if reject:
        def refused(command):
            assert command == "G43 H99"
            return CommandResult("fixture", command, CommandStatus.REJECTED, "refused")
        monkeypatch.setattr(b, "mdi", refused)
    assert p.cal.apply().ok
    win.units.set_units(DisplayUnits.INCH)
    step(win, clock, 0.1)
    s = b.snapshot
    assert next(t for t in s.tools if t.number == 99).z_offset_in == pytest.approx(true_len)
    assert "55.880 mm" in p.cal.chip.text()
    assert p.cal.chip.level == ("warn" if reject else "ok")
    assert ("G43" in p.cal.chip.text()) == reject
    assert s.offsets.tool_length_in == pytest.approx(PROBE_LEN if reject else true_len)
    assert s.offsets.wcs[0][2] == pytest.approx(-3.0)             # work zero kept


def test_ring_size_is_checked(win, clock):
    p, b = _in_ring(win, clock)
    p.cal.ring_id.set_value_in(0.1)
    step(win, clock, 0.05)
    assert "ring ID" in p.cal.tip_block_reason(b.snapshot)
    assert not p.cal.btn_tip.isEnabled()


# -- boss and corner from outside ---------------------------------------------

def _outside_ready(win, clock, kind, x, y):
    p = ready_probe(win, clock, z=-0.5)                # tip work Z = gauge - 2.5
    b = win.backend
    assert b.set_tool(ToolEntry(99, PROBE_LEN, 0.2, "work probe")).ok
    b.sim_surface_z = None
    assert b.mdi(f"G53 G0 X{x} Y{y} Z-0.2").ok
    settle(win, clock)
    p.set_cycle(kind)
    p.out_probe_z.set_value_in(-3.8)
    p.out_clear_z.set_value_in(-3.0)
    step(win, clock, 0.05)
    assert "highest stock, fixture or clamp" in p.chip_ready.text()
    type_obstruction(p, "-3.5")
    step(win, clock, 0.05)
    return p, b


def type_obstruction(p, text):
    p.out_obstruction.edit.setText(text)
    p.out_obstruction.edit.setModified(True)
    p.out_obstruction.edit.editingFinished.emit()


def test_obstruction_height_entry_rules(win, clock):
    p, b = _outside_ready(win, clock, "boss", 5.0, 4.3)
    p.out_size.set_value_in(2.0)
    step(win, clock, 0.05)
    assert p.btn_probe.isEnabled(), p.chip_ready.text()
    type_obstruction(p, "-3.0")                           # equal to clearance
    step(win, clock, 0.05)
    assert "above the highest obstruction" in p.chip_ready.text()
    assert not p.btn_probe.isEnabled()
    type_obstruction(p, "")                               # cleared: missing again
    step(win, clock, 0.05)
    assert "highest stock" in p.chip_ready.text()
    # metric display: typed in mm, held in inches, same rules
    win.units.set_units(DisplayUnits.MM)
    type_obstruction(p, "-88.9")                          # -3.5 in
    step(win, clock, 0.05)
    assert p.out_obstruction.value_in() == pytest.approx(-3.5)
    assert p.btn_probe.isEnabled(), p.chip_ready.text()
    type_obstruction(p, "-76.2")                          # -3.0 in: equal
    step(win, clock, 0.05)
    assert not p.btn_probe.isEnabled()
    type_obstruction(p, "-88.9")
    step(win, clock, 0.05)
    win.units.set_units(DisplayUnits.INCH)                # a display switch keeps it
    step(win, clock, 0.05)
    assert p.out_obstruction.edit.text() == "-3.5000"
    assert p.btn_probe.isEnabled(), p.chip_ready.text()
    # a work-frame change wipes the entry and says why
    assert b.set_work_offset("G54", {2: -0.1}).ok
    step(win, clock, 0.1)
    assert p.out_obstruction.value_in() is None
    assert p.out_obstruction.edit.text() == ""
    assert "changed" in p.lbl_obstruction.text()
    assert not p.btn_probe.isEnabled()


def test_boss_centre_measured_from_outside_and_applied(win, clock):
    p, b = _outside_ready(win, clock, "boss", 5.1, 4.2)
    b.sim_block = (3.9, 6.1, 3.2, 5.4, -1.0)
    p.out_size.set_value_in(2.0)
    step(win, clock, 0.05)
    assert not p.outside_box.isHidden() and not p.out_margin.isHidden()
    assert p.btn_probe.text() == "Probe boss" and p.btn_probe.isEnabled(), p.chip_ready.text()
    assert p.start_probe().ok
    run_cycle(win, clock, limit=600.0)
    m = p.measurement
    assert m is not None, p.chip_result.text()
    assert m.fit.centre_work == (pytest.approx(5.0), pytest.approx(4.3))
    assert m.fit.diameter_x == pytest.approx(2.0)
    assert "Size X / Y" in p.result_captions[1].text()
    assert p.apply().ok
    step(win, clock, 0.1)
    w = b.snapshot.offsets.wcs[0]
    assert (w[0], w[1]) == (pytest.approx(5.0), pytest.approx(4.3))


def test_corner_from_outside_and_refusals(win, clock):
    p, b = _outside_ready(win, clock, "corner", 2.5, 1.5)
    b.sim_block = (2.9, 9.0, 1.9, 9.0, -1.0)
    p.out_size.set_value_in(0.5)
    p.cmb_corner.setCurrentIndex(p.cmb_corner.findText("front left"))
    step(win, clock, 0.05)
    assert p.out_margin.isHidden() and not p.cmb_corner.isHidden()
    p.out_clear_z.set_value_in(-4.0)                     # below the probing Z
    step(win, clock, 0.05)
    assert "above the probing Z" in p.chip_ready.text() and not p.btn_probe.isEnabled()
    p.out_clear_z.set_value_in(-3.0)
    step(win, clock, 0.05)
    assert p.start_probe().ok
    run_cycle(win, clock, limit=600.0)
    m = p.measurement
    assert m is not None, p.chip_result.text()
    assert m.fit.centre_work == (pytest.approx(3.0), pytest.approx(2.0))
    assert "corner" in p.result_captions[0].text()


@pytest.mark.parametrize("stage", ["work", "pending", "tool"])
def test_stale_probe_result_cannot_return_on_reconnect(win, clock, stage):
    from dataclasses import replace
    from machine.interface import Freshness

    p = ready_setter(win, clock) if stage == "tool" else ready_probe(win, clock)
    assert (p.start_tool() if stage == "tool" else p.start_probe()).ok
    if stage != "pending":
        run_cycle(win, clock, limit=120)
        assert p.measurement or p.tool_measurement
    p.update_snapshot(replace(win.backend.snapshot, freshness=Freshness.STALE))
    run_cycle(win, clock, limit=120)
    assert p.measurement is None and p.tool_measurement is None
    assert not p.btn_apply.isEnabled()


def test_disconnect_discards_calibration(win, clock):
    from dataclasses import replace

    p = ready_probe(win, clock, z=-0.5)
    b = win.backend
    assert b.set_work_offset("G54", {2: -3.0}).ok                 # G54 Z at machine -3
    step(win, clock, 0.1)
    true_len = 2.2                                                # trips at Z -0.55
    b.sim_surface_z = -3 + 0.25 + true_len                        # plane at work Z 0.25
    p.cal.plane.set_value_in(0.25)
    step(win, clock, 0.05)
    assert p.cal.start_length().ok
    run_calibration(win, clock)
    assert p.cal.length
    p.update_snapshot(replace(b.snapshot, connected=False))
    p.update_snapshot(b.snapshot)
    assert p.cal.length is None


def test_work_apply_preserves_newer_offset(win, clock):
    p = ready_probe(win, clock)
    assert p.start_probe().ok
    run_cycle(win, clock)
    b = win.backend
    assert b.set_work_offset("G54", {0: 0.125}).ok
    step(win, clock, 0.1)
    assert p.btn_apply.isEnabled()  # Z proposal unaffected by X
    assert b.set_work_offset("G54", {2: 0.25}).ok
    step(win, clock, 0.1)
    assert not p.btn_apply.isEnabled()
    assert p.apply() is None
    assert b.snapshot.offsets.wcs[0][2] == 0.25


def test_tool_apply_preserves_newer_length(win, clock):
    p = ready_setter(win, clock)
    assert p.start_tool().ok
    run_cycle(win, clock, limit=120)
    assert p.btn_apply_tool.isEnabled()
    b = win.backend
    assert b.set_tool(ToolEntry(1, 1.75, 0.125)).ok
    step(win, clock, 0.1)
    assert not p.btn_apply_tool.isEnabled()
    assert p.apply_tool() is None
    assert next(t.z_offset_in for t in b.snapshot.tools if t.number == 1) == 1.75



def test_work_probe_refuses_commanded_spindle(win, clock):
    ready_probe(win, clock)
    b = win.backend
    assert b.spindle(1, 12000).ok
    step(win, clock, 0.1)
    before = b.snapshot
    result = b.probe_cycle("work")
    assert not result.ok and "spindle" in result.reason
    step(win, clock, 0.2)
    assert not b.snapshot.probe_busy
    assert before.offsets == b.snapshot.offsets
    assert before.axes == b.snapshot.axes


@pytest.mark.parametrize("pending", [False, True])
def test_obstruction_requires_reentry_after_status_gap(win, clock, pending):
    from dataclasses import replace
    from machine.interface import Freshness

    p, b = _outside_ready(win, clock, "boss", 5.0, 4.3)
    p.out_size.set_value_in(2.0)
    step(win, clock, 0.05)
    assert p.btn_probe.isEnabled()
    field = p.out_obstruction
    if pending:
        type_obstruction(p, "")
        field.edit.setText("-3.6")
        field.edit.setModified(True)
    p.update_snapshot(replace(b.snapshot, freshness=Freshness.STALE))
    assert field.value_in() is None and not field.edit.text()
    assert not field.isEnabled()
    p.update_snapshot(b.snapshot)
    assert field.isEnabled() and not p.btn_probe.isEnabled()
    assert "again" in p.lbl_obstruction.text()
    type_obstruction(p, "-3.5")
    step(win, clock, 0.05)
    assert p.btn_probe.isEnabled()


def test_pending_obstruction_stays_uncommitted_and_expires_on_frame_change(win, clock):
    p, b = _outside_ready(win, clock, "boss", 5.0, 4.3)
    type_obstruction(p, "")
    field = p.out_obstruction
    field.edit.setText("-3.")
    field.edit.setModified(True)
    step(win, clock, 0.1)
    assert field.edit.text() == "-3." and field.value_in() is None
    assert not p.btn_probe.isEnabled()
    field.edit.setText("-3.5")
    field.edit.setModified(True)
    assert b.set_work_offset("G54", {2: -0.1}).ok
    step(win, clock, 0.1)
    assert not field.edit.text() and field.value_in() is None
    assert "changed" in p.lbl_obstruction.text()
    assert not p.btn_probe.isEnabled()


def test_probe_edits_survive_status_refresh(win, clock):
    p, b = _in_ring(win, clock)
    for field in (p.entries["search_in"], p.surface, p.cal.ring_id):
        before = field.value_in()
        field.edit.setText("1.")
        field.edit.setModified(True)
        step(win, clock, 0.1)
        assert field.edit.text() == "1." and field.value_in() == before
        if field is p.cal.ring_id:
            assert not p.cal.btn_tip.isEnabled()
        elif field is not p.surface:
            assert not p.btn_probe.isEnabled() and not p.cal.btn_tip.isEnabled()
        field.set_value_in(before)


def test_changed_search_stops_next_calibration_pass(win, clock):
    p, b = _in_ring(win, clock)
    assert p.cal.start_tip().ok
    search = p.entries["search_in"]
    search.set_value_in(search.value_in() + 0.01)
    run_calibration(win, clock)
    assert p.cal.tip is None
    assert "settings changed" in p.cal.chip.text()


def test_changed_ring_reference_discards_passes(win, clock):
    p, b = _in_ring(win, clock)
    before = b.snapshot.tools
    assert p.cal.start_tip().ok
    p.cal.ring_id.set_value_in(p.cal.ring_id.value_in() + 0.01)
    run_calibration(win, clock)
    assert p.cal.tip is None and "Ring diameter" in p.cal.chip.text()
    assert not p.cal.btn_apply.isEnabled() and b.snapshot.tools == before


def test_changed_plane_reference_refuses_apply_before_next_poll(win, clock):
    p = ready_probe(win, clock, z=-0.5)
    b = win.backend
    assert b.set_work_offset("G54", {2: -3.0}).ok
    b.sim_surface_z = -0.55
    p.cal.plane.set_value_in(0.25)
    step(win, clock, 0.1)
    assert p.cal.start_length().ok
    run_calibration(win, clock)
    assert p.cal.length is not None
    before = b.snapshot.tools
    p.cal.plane.set_value_in(0.5)
    assert p.cal.apply() is None
    step(win, clock, 0.1)
    assert p.cal.length is None and "Plane height" in p.cal.chip.text()
    assert not p.cal.btn_apply.isEnabled() and b.snapshot.tools == before


@pytest.mark.parametrize("setter", [False, True])
def test_rejected_retry_discards_old_proposal(win, clock, monkeypatch, setter):
    p = (ready_setter if setter else ready_probe)(win, clock)
    start = p.start_tool if setter else p.start_probe
    button = p.btn_apply_tool if setter else p.btn_apply
    assert start().ok
    run_cycle(win, clock)
    assert button.isEnabled()
    refused = CommandResult("retry", "probe_cycle", CommandStatus.REJECTED, "fixture refusal")
    monkeypatch.setattr(win.backend, "probe_cycle", lambda *args: refused)
    assert not start().ok
    assert not button.isEnabled()
    assert (p.apply_tool if setter else p.apply)() is None
    step(win, clock, 0.05)
    assert not button.isEnabled()
    assert (p.tool_measurement if setter else p.measurement) is None


def test_pending_surface_does_not_hide_offset_change(win, clock):
    p = ready_probe(win, clock)
    assert p.start_probe().ok
    run_cycle(win, clock)
    assert p.btn_apply.isEnabled()
    p.surface.edit.setModified(True)
    original = p.measurement.g5x
    for value in (original + 0.1, original):
        assert win.backend.set_work_offset("G54", {2: value}).ok
        step(win, clock, 0.05)
    p.surface.edit.setModified(False)
    step(win, clock, 0.05)
    assert p.measurement is None
    assert not p.btn_apply.isEnabled()
    assert p.apply() is None

@pytest.mark.parametrize("stage", ["work", "setter", "boss"])
def test_unfinished_entry_blocks_probe_click_before_poll(win, clock, monkeypatch, stage):
    if stage == "boss":
        p, _ = _outside_ready(win, clock, "boss", 5.0, 4.3)
        p.out_size.set_value_in(2.0)
        step(win, clock, 0.05)
        field = p.out_clear_z
    else:
        p = (ready_setter if stage == "setter" else ready_probe)(win, clock)
        field = next(iter(p.entries.values()))
    button = p.btn_measure_tool if stage == "setter" else p.btn_probe
    assert button.isEnabled()
    field.edit.setText("-")
    field.edit.setModified(True)
    # A keyboard activation can precede the next snapshot/UI refresh.
    calls = []
    original = win.backend.probe_cycle

    def record(*args):
        calls.append(args)
        return original(*args)

    monkeypatch.setattr(win.backend, "probe_cycle", record)
    button.click()
    assert not calls
    assert field.edit.isModified() and field.edit.text() == "-"
    chip = p.chip_tool_result if stage == "setter" else p.chip_result
    assert "Finish" in chip.text()
