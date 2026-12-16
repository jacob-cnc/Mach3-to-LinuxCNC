"""PR4 result parity using a single measured surface across display changes."""

import pytest

from machine.units import DisplayUnits
from tests.gui.test_main_window import step, win  # noqa: F401
from tests.gui.test_probing_tab import ready_probe, run_cycle


def test_probe_result_unit_round_trip(win, clock):
    p = ready_probe(win, clock)
    assert p.start_probe().ok
    run_cycle(win, clock)
    before = win.backend.snapshot.offsets
    for units, trip, proposal in (
            (DisplayUnits.INCH, "-1.2000", "-3.7000"),
            (DisplayUnits.MM, "-30.480", "-93.980"),
            (DisplayUnits.INCH, "-1.2000", "-3.7000"),
            (DisplayUnits.MM, "-30.480", "-93.980")):
        win.units.set_units(units)
        step(win, clock, 0.05)
        assert p.lbl_trip.text() == trip
        assert p.lbl_proposed.text().split() == ["G54", proposal]
        assert p.lbl_change.text() == proposal
        assert p.proposed() == pytest.approx(-3.7)
        assert win.backend.snapshot.offsets == before
        assert p.btn_apply.isEnabled()
    assert p.apply().ok
    step(win, clock, 0.1)
    assert win.backend.snapshot.offsets.wcs[0][2] == pytest.approx(-3.7)
    assert not p.btn_apply.isEnabled()
