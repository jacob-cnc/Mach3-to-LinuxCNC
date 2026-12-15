"""Mock G-code reader: the codes a guided-resume preamble uses."""

import pytest

from machine.gcode_sim import Reader, read_program


def test_g53_words_are_machine_coordinates():
    rd = Reader(start=(1.0, 1.0, 0.0), offset=(2.0, 3.0, -4.0))
    blk = rd.read_line(1, "G53 G0 Z0")
    assert not blk.unsupported
    assert blk.moves[0].end == pytest.approx((1.0, 1.0, 4.0))   # work = machine - offset
    blk = rd.read_line(2, "G0 X0")                              # G53 is not modal
    assert blk.moves[0].end == pytest.approx((0.0, 1.0, 4.0))


def test_g53_with_an_arc_is_refused():
    rd = Reader()
    assert rd.read_line(1, "G53 G2 X1 I0.5").unsupported


def test_g4_dwell_has_no_motion():
    blk = Reader().read_line(1, "G4 P3")
    assert blk.dwell_s == 3.0 and not blk.moves and not blk.unsupported
    assert Reader().read_line(1, "G4 P1 X2").unsupported


def test_wcs_and_tool_length_words_without_a_hook_are_recorded_only():
    b = read_program("G55\nG43 H4\nG43\nG49\nG59.3")
    assert b[0].wcs_index == 1
    assert b[1].tlo_tool == 4
    assert b[2].tlo_tool == -1            # current tool
    assert b[3].tlo_tool == 0
    assert b[4].wcs_index == 8
    assert not any(x.unsupported for x in b)


def test_hook_rebases_position_before_the_move():
    seen = []

    def hook(blk):
        seen.append((blk.wcs_index, blk.tlo_tool))
        return (0.0, 0.0, 1.0)            # tool length 1 in on Z

    rd = Reader(start=(0.0, 0.0, 2.0), modal_hook=hook)
    blk = rd.read_line(1, "G43 H1 G0 Z0.5")
    assert seen == [(None, 1)]
    # Machine Z was 2; with the new offset the same point reads 1 in work.
    assert blk.moves[0].start[2] == pytest.approx(1.0)
    assert blk.moves[0].end[2] == pytest.approx(0.5)


def test_m6_reports_the_selected_tool():
    b = read_program("T3\nM6\nT5 M6\nM6 T7")
    assert b[1].tool_change == 3
    assert b[2].tool_change == 5
    assert b[3].tool_change == 7
    assert b[0].tool_change is None
