"""Probing tab against the offline mock: Z surface with the work probe.

The mock models the part as the machine Z (gauge line) at which the probe
touches (``sim_surface_z``); SIM test 31 runs the same cycle in LinuxCNC.
"""

import pytest

from gui.probing.probing_tab import ProbingTab
from machine.interface import ToolEntry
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
    assert "length set" in p.chip_tool_result.text()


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
