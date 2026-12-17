"""P4.7 initial SIM subset (docs/program-handoff.md)."""

import os

import pytest

from machine.program_subset import scan

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SETUP = "G20 G17 G90 G94\nG54\n"


def ex(name):
    with open(os.path.join(ROOT, "examples", name)) as f:
        return f.read()


def test_examples_are_inside_the_subset():
    assert scan(ex("demo_pocket_outline.ngc"), tools={1}).ok
    assert scan(ex("demo_tool_change_part.ngc"), tools={1}).ok


@pytest.mark.parametrize("body,line,why", [
    ("G0 X1\nG21\n", 4, "unit change after motion"),
    ("G18\n", 3, "G18 is outside"),
    ("G91 G0 X1\n", 3, "G91 is outside"),
    ("G10 L2 P1 X0\n", 3, "G10 is outside"),
    ("G92 X0\n", 3, "G92 is outside"),
    ("G0 X0 Y0\nG2 X1 Y0 R0.5 F10\n", 4, "R word"),
    ("G0 X0 Y0\nG2 X1 Y0 Z-1 I0.5 P2 F10\n", 4, "P word"),
    ("G0 X0 Y0\nG2 X1 Y0 I0.5 P2 F10\n", 4, "P word"),
    ("G0 X0\nG2 X1 Y0 I0.5 F10\n", 4, "arc start is not known"),
    ("G19\n", 3, "G19 is outside"),
    ("G81 X1 Y1 Z-1 R0.1 F5\n", 3, "explicit G98 or G99"),
    ("G98 G85 X1 Y1 Z-1 R0.1 F5\n", 3, "G85 is outside"),
    ("G38.2 Z-1 F5\n", 3, "G38.2 is outside"),
    ("G0 A10\n", 3, "rotary"),
    ("#1 = 2\n", 3, "parameters"),
    ("G0 X[1+1]\n", 3, "expressions"),
    ("o100 while [1]\n", 3, "O-word"),
    ("o100 sub\n", 3, "no endsub"),
    ("M98 P1\n", 3, "M98 is outside"),
    ("M64 P0\n", 3, "M64 is outside"),
    ("G1 X1\n", 3, "positive F"),
    ("G1 X1 F0\n", 3, "feed must be positive"),
    ("M3\n", 3, "positive S"),
    ("M4 S100\n", 3, "M4 is outside"),
    ("T1 M6\nG43 H2\n", 4, "does not match"),
    ("T1 M6\nG43\n", 4, "explicit H"),
    ("T7 M6\n", 3, "not in the tool table"),
    ("G4\n", 3, "G4 needs P"),
    ("G53 G0 X0 Z0\n", 3, "G53 only as G53 G0 Z"),
    ("G1 X1 F10 @\n", 3, "unrecognized"),
])
def test_outside_the_subset(body, line, why):
    r = scan(SETUP + body, tools={1, 2})
    assert not r.ok
    assert r.line == line and why in r.reason, r.problems


def test_setup_must_come_before_the_first_move():
    r = scan("G0 X1\n")
    assert r.line == 1 and "G20 or G21, G17, G90, G94, G54" in r.reason
    r = scan("G20 G90 G94 G54\nG0 X1\n")
    assert r.line == 2 and r.reason.endswith("must set G17")


def test_modal_arc_lines_are_checked_too():
    r = scan(SETUP + "G0 X0 Y0\nG1 F10\nG2 X1 Y0 I0.5\nX0 Y0 R0.5\n")
    assert not r.ok and r.line == 6


def test_blank_or_comment_only_fails():
    assert not scan("").ok
    assert scan("(only a comment)\n%\n").reason == "blank or comment-only program"


def test_coolant_and_cancellations_are_allowed():
    r = scan(SETUP + "G40 G49 G80\nM8\nM7\nG0 X1 Y1\nM9\nM30\n")
    assert r.ok, r.problems


def test_restart_preamble_may_retract_and_dwell_but_the_body_may_not():
    pre = "(resume)\nG20 G90 G17 G40 G80 G94\nG53 G0 Z-0.01\nT1 M6\nG43 H1\nG54 G17 G20 G90\n" \
          "S12000 M3\nG4 P3\nG0 X1 Y1\n"
    body = "G1 Z-0.1 F10\nG1 X2\nM2\n"
    assert scan(pre + body, tools={1}, restart_preamble_lines=9).ok
    # The CAM subset (Q3, 2026-12-17) allows G53 G0 Z and G4 P in any program.
    assert scan(pre + "G4 P1\n" + body, tools={1}, restart_preamble_lines=9).ok
    assert not scan(pre + "G53 G0 X1 Z0\n" + body, tools={1}, restart_preamble_lines=9).ok


def test_restart_preamble_uses_the_spindle_tool_for_g43():
    text = ("G20 G90 G17 G40 G80 G94\nG53 G0 Z-0.01\nG43 H1\nG54 G17 G20 G90\n"
            "S12000 M3\nG4 P3\nG0 X1 Y0\nG1 Z-0.05 F20\nM5\nM2\n")
    assert scan(text, {1}, restart_preamble_lines=6, spindle_tool=1).ok
    assert not scan(text, {1}, restart_preamble_lines=6, spindle_tool=2).ok
    # a fresh program never inherits the spindle tool
    assert not scan(text.replace("G53 G0 Z-0.01\n", "").replace("G4 P3\n", ""),
                    {1}, spindle_tool=1).ok


@pytest.mark.parametrize("blocks", [
    "T2\nG43 H2",
    "T1 M6\nT2\nG43 H2",
    "T1 M6\nT0 M6\nT1\nG43 H1",
    "T0 M6\nG43 H0",
])
def test_length_requires_changed_tool(blocks):
    result = scan(SETUP + blocks + "\nM2\n", tools={0, 1, 2}, spindle_tool=2)
    assert not result.ok
    assert "M6" in result.reason


def test_split_change_and_restart_preselection():
    assert scan(SETUP + "T2\nM6\nG43 H2\nM2\n", tools={2}).ok
    result = scan(SETUP + "T2\nG43 H2\nM2\n", {1, 2}, 2, spindle_tool=1)
    assert not result.ok


@pytest.mark.parametrize("blocks", [
    "T1.5 M6\nG43 H1", "T1 M6\nG43 H1.5", "T-1 M6\nG43 H-1",
    "T2 T1 M6\nG43 H1", "T1 M6\nG43 H1 H2",
])
def test_tool_identity_is_unambiguous(blocks):
    assert not scan(SETUP + blocks + "\nM2\n").ok


def test_cam_q3_subset_is_accepted():
    """The Conversational Mill post's output (Q3, 2026-12-17)."""
    text = ("G20 G17 G90 G94 G40 G49 G80 G91.1 ; header\nG55\nG53 G0 Z0\nT1 M6\nG43 H1\n"
            "S10000 M3\nG4 P2\nG0 X0 Y0\nG0 Z0.1\nG1 Z0 F10\n"
            "G2 X0 Y0 Z-0.05 I0.5 J0\nG3 X1 Y0 Z-0.1 I0.5\nG0 Z0.5\n"
            "(MSG, check the part)\nM1\nG99 G73 X1 Y1 Z-0.2 R0.1 Q0.05\nX2 Y1\nG80\n"
            "(MSG, flip the part)\nM0\nG59.3\nG0 X0 Y0\nM5\nM2\n")
    r = scan(text, {1})
    assert r.ok, r.problems
