"""Tool drawing shape read from the tool comment (machine/tool_shape.py)."""

import math

import pytest

from machine.tool_shape import (
    BALL, BULL, DRILL, FACE, FLAT, SPOT, TAP, VBIT, classify, tool_shape,
)


@pytest.mark.parametrize("comment,kind,angle", [
    ("1/4 in 3-flute carbide", FLAT, 0), ("", FLAT, 0), ("sim end mill placeholder", FLAT, 0),
    ("1/8 Ball nose", BALL, 0), ("ballnose 2fl", BALL, 0),
    ("chamfer 90deg", VBIT, 90), ("V-bit 60°", VBIT, 60), ("engraver", VBIT, 90),
    ("spot drill 120 deg", SPOT, 120), ("#7 drill", DRILL, 118), ("jobber drill 135deg", DRILL, 135),
    ("2in face mill", FACE, 0), ("fly cutter", FACE, 0), ("1/4-20 tap", TAP, 0),
])
def test_classify(comment, kind, angle):
    k, a, _ = classify(comment)
    assert k == kind and a == angle


def test_bull_corner_radius_inch_and_mm():
    assert classify("bull R0.03")[2] == pytest.approx(0.03)
    assert classify("bull nose CR 0.5mm")[2] == pytest.approx(0.5 / 25.4)
    assert tool_shape(0.375, 2.0, "bull").corner_in == pytest.approx(0.375 / 8)


def test_unknown_size_is_nominal_and_flagged():
    sh = tool_shape(0.0, 0.0, "")
    assert not sh.diameter_known and not sh.length_known
    assert sh.diameter_in > 0 and sh.length_in > 0


def test_outline_starts_at_the_tip_centre_and_reaches_the_flute_top():
    for comment in ("flat", "ball", "bull R0.02", "chamfer 90deg", "drill", "face"):
        sh = tool_shape(0.5, 2.0, comment)
        pts = sh.outline()
        assert pts[0] == (0.0, 0.0)
        assert pts[-1] == pytest.approx((0.25, sh.flute_in))
        assert sh.flute_in <= sh.length_in


def test_v_tip_height_follows_the_angle():
    sh = tool_shape(0.5, 2.0, "chamfer 90deg")
    assert sh.tip_height_in == pytest.approx(0.25)
    assert tool_shape(0.5, 2.0, "drill").tip_height_in == pytest.approx(
        0.25 / math.tan(math.radians(59)))


def test_tag_round_trips_and_keeps_the_note():
    from machine.tool_shape import ToolSpec, format_comment, parse_comment
    for spec, note in ((ToolSpec("bull", 0.03, 0, 0.75, 4), "3/8 carbide"),
                       (ToolSpec("vbit", 0, 60.0), ""), (ToolSpec("flat"), "Harvey 1234"),
                       (ToolSpec("drill", 0, 118.0, 1.5), "#7")):
        c = format_comment(spec, note)
        assert ";" not in c and len(c) < 80
        back, n, tagged = parse_comment(c)
        assert tagged and back == spec and n == note


def test_untagged_comment_is_guessed_not_tagged():
    from machine.tool_shape import parse_comment
    spec, note, tagged = parse_comment("[not a tag] 1/8 ball")
    assert not tagged and spec.kind == "ball" and note == "[not a tag] 1/8 ball"


def test_spec_problems():
    from machine.tool_shape import ToolSpec, spec_problem
    assert spec_problem(ToolSpec("bull"), 0.375) == "bull nose needs a corner radius"
    assert "half" in spec_problem(ToolSpec("bull", 0.25), 0.375)
    assert spec_problem(ToolSpec("bull", 0.03), 0.375) == ""
    assert "angle" in spec_problem(ToolSpec("vbit", 0, 0), 0.5)
    assert spec_problem(ToolSpec("flat"), 0.0) == ""
