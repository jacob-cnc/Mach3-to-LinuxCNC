"""Compare equivalent word orders at a unit transition in the offline reader."""
import pytest

from machine.gcode_sim import read_program


@pytest.mark.parametrize("initial,units,length,feed", [
    ("G20", "G21", 25.4, 254),
    ("G21", "G20", 1, 10),
])
@pytest.mark.parametrize("motion", ["G1", "G2", "G3"])
def test_block_units(initial, units, length, feed, motion):
    center = "" if motion == "G1" else f" I{length / 2} J0"
    body = f"{motion} X{length} F{feed}{center}"
    first, following = read_program(f"{body} {units}\nG1 Y{length}", units=initial)
    reference = read_program(f"{units} {body}", units=initial)[0]
    assert first.units == units
    assert first.moves == reference.moves
    assert first.moves[0].end == pytest.approx((1, 0, 0))
    assert first.moves[0].feed_in_min == pytest.approx(10)
    assert following.moves[0].end == pytest.approx((1, 1, 0))
    assert following.moves[0].feed_in_min == pytest.approx(10)
