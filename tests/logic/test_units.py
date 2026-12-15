"""Unit contract (PROJECT_PLAN 'Inch and metric behavior' acceptance fixture)."""

import pytest

from machine.gcode_sim import read_program
from machine.units import (
    DisplayUnits, MM_PER_INCH, format_feed, format_increment, format_length,
    from_display, to_display,
)

IN, MM = DisplayUnits.INCH, DisplayUnits.MM


def test_exact_factor():
    assert MM_PER_INCH == 25.4
    assert to_display(1.0, MM) == 25.4
    assert from_display(25.4, MM) == 1.0


def test_increment_is_not_rounded():
    assert format_increment(0.001, MM) == "0.0254 mm"
    assert format_increment(0.0001, MM) == "0.00254 mm"
    assert format_increment(0.001, IN) == "0.001 in"


def test_feed_display():
    assert format_feed(10.0, MM) == "254 mm/min"
    assert format_feed(10.0, IN) == "10.0 in/min"


def test_dro_format_no_negative_zero():
    assert format_length(-0.00001, IN) == "+0.0000"
    assert format_length(1.0, MM) == "+25.400"
    assert format_length(-1.25, IN) == "-1.2500"


@pytest.mark.parametrize("val", [0.0, 1.0, -3.21, 0.0001, 12.3456789])
def test_round_trip_repeated_toggles(val):
    v = val
    for _ in range(100):
        v = from_display(to_display(v, MM), MM)
    assert v == pytest.approx(val, abs=1e-12)


def test_g20_and_g21_moves_have_identical_endpoints():
    a = read_program("G20 G90\nG1 X1.000 F10\n")
    b = read_program("G21 G90\nG1 X25.400 F254\n")
    ea = a[1].moves[0].end
    eb = b[1].moves[0].end
    assert ea == pytest.approx(eb, abs=1e-12)
    assert a[1].moves[0].feed_in_min == pytest.approx(b[1].moves[0].feed_in_min)
