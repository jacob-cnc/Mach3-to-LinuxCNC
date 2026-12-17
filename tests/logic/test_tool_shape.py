"""Tool drawing shape read from the tool comment (machine/tool_shape.py)."""

import math

import pytest

from machine.tool_shape import (
    BALL, BULL, CHAMFER, DRILL, FACE, FLAT, SPOT, TAP, THREAD, VBIT, classify, tool_shape,
)


@pytest.mark.parametrize("comment,kind,angle", [
    ("1/4 in 3-flute carbide", FLAT, 0), ("", FLAT, 0), ("sim end mill placeholder", FLAT, 0),
    ("1/8 Ball nose", BALL, 0), ("ballnose 2fl", BALL, 0),
    ("chamfer 90deg", CHAMFER, 90), ("V-bit 60°", VBIT, 60), ("engraver", VBIT, 90),
    ("1/4 thread mill", THREAD, 60),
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
    sh = tool_shape(0.5, 2.0, "V-bit 90deg")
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
    spec, note, tagged = parse_comment("1/8 ball [Harvey]")
    assert not tagged and spec.kind == "ball" and note == "1/8 ball [Harvey]"
    # no closing bracket: not a tag at all (same rule as the CAM contract)
    spec, note, tagged = parse_comment("[BULL CR=0.03")
    assert not tagged and note == "[BULL CR=0.03"


def test_spec_problems():
    from machine.tool_shape import ToolSpec, spec_problem
    assert "corner radius" in spec_problem(ToolSpec("bull"), 0.375)
    assert "half" in spec_problem(ToolSpec("bull", 0.25), 0.375)
    assert spec_problem(ToolSpec("bull", 0.03), 0.375) == ""
    assert spec_problem(ToolSpec("vbit", 0, 0), 0.5) == ""     # A optional: drawn at 90
    assert "angle" in spec_problem(ToolSpec("vbit", 0, 200.0), 0.5)
    assert spec_problem(ToolSpec("flat"), 0.0) == ""


@pytest.mark.parametrize("comment", [
    "[BULL CR=0.03.0 N=4] x",      # garbled number
    "[BULL CR=. N=4]",             # no digits
    "[BULL CR=abc]",               # not a number (fails the tag pattern)
    "[BULL CR=0.03 N=4.7]",        # flute count must be whole
    "[BULL CR=0.03 CR=0.04]",      # duplicate
    "[BULL CR=0.03 X=1]",          # unknown key
    "[FLAT CR=0.03]",              # CR does not belong to a flat mill
    "[BULL N=4]",                  # bull nose without a corner radius
    "[VBIT A=200]",                # angle out of range
    "[not a tag] 1/8 ball",        # any leading [...] is a tag; unknown kind
    "[THREAD A=60 ROWS=4 TL=0.5]", # multi-form thread needs a pitch
    "[THREAD A=60 TL=0.5]",        # rows required
    "[THREAD A=60 ROWS=1 TL=0.5 PMIN=0.08 PMAX=0.04]",  # range reversed
    "[CHAMFER TD=0.05]",           # chamfer needs its angle
    "[CHAMFER A=90 V=2]",          # unsupported tag version
    "[BULL CR=0.03 V=1 V=1]",      # duplicate V
    "[BULL CR=0.03 V=x]",          # malformed V
])
def test_malformed_tag_is_rejected_not_read_as_zero(comment):
    from machine.tool_shape import ToolTagError, parse_comment, parse_tag, tag_problem
    with pytest.raises(ToolTagError):
        parse_tag(comment)
    assert tag_problem(comment)
    spec, note, tagged = parse_comment(comment)
    assert not tagged and note == comment
    assert spec.corner_in == spec.angle_deg == spec.flute_in == 0 and spec.flutes == 0


def test_good_tag_and_plain_comment_have_no_problem():
    from machine.tool_shape import parse_tag, tag_problem
    assert tag_problem("[BULL CR=0.0300 FL=0.7500 N=4] 3/8 carbide") == ""
    assert tag_problem("3/8 bull nose R0.03") == "" and parse_tag("3/8 bull") is None
    assert tag_problem("[bull CR=0.03]") == ""      # kind is case-blind, as in the CAM
    assert tag_problem("[DRILL]") == ""
    assert tag_problem("[BULL CR=0.03 V=1]") == "" and tag_problem("[DRILL V=1.0]") == ""
    assert tag_problem("[CHAMFER A=90 V=2]") == "unsupported tag version V=2"


def test_thread_and_chamfer_tags_round_trip():
    from machine.tool_shape import ToolSpec, format_comment, parse_comment, spec_problem
    single = ToolSpec("thread", 0, 60.0, 0, 3, rows=1, pmin_in=0.04, pmax_in=0.08,
                      tooth_in=0.05, ofs_in=0.01, reach_in=0.6)
    multi = ToolSpec("thread", 0, 60.0, 0, 0, rows=5, pitch_in=0.05, tooth_in=0.25,
                     ofs_in=0.02, reach_in=0.75)
    cham = ToolSpec("chamfer", 0, 90.0, 0, 4, tip_in=0.05, reach_in=0.5)
    for spec in (single, multi, cham):
        c = format_comment(spec, "note")
        assert c.startswith("[" + spec.kind.upper() + " ") and ";" not in c
        back, note, tagged = parse_comment(c)
        assert tagged and back == spec and note == "note"
        assert spec_problem(spec, 0.25) == ""
    assert format_comment(multi, "") == \
        "[THREAD A=60 ROWS=5 P=0.0500 TL=0.2500 OFS=0.0200 RCH=0.7500 V=1]"
    assert format_comment(cham, "") == "[CHAMFER A=90 TD=0.0500 RCH=0.5000 N=4 V=1]"
    assert "tip" in spec_problem(ToolSpec("chamfer", 0, 90.0, tip_in=0.3), 0.25)


def test_thread_and_chamfer_shapes():
    from machine.tool_shape import ToolSpec, tool_shape
    th = tool_shape(0.25, 2.0, ToolSpec("thread", 0, 60.0, rows=1, tooth_in=0.05, ofs_in=0.01))
    assert abs(th.flute_in - 0.06) < 1e-9       # drawn as the tooth band
    ch = tool_shape(0.5, 2.0, ToolSpec("chamfer", 0, 90.0, tip_in=0.1))
    assert abs(ch.tip_height_in - 0.2) < 1e-9   # (0.25 - 0.05) / tan(45)
    assert ch.outline()[1] == (0.05, 0.0)
