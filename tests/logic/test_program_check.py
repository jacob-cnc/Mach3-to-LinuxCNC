"""Interpreter check: canonical-output parsing (format captured from rs274 2.9.6)."""

import os
import pytest

from machine.linuxcnc_files import IniFiles
from machine.program_check import check_program, number_lines, parse_canon

LIMITS = ((0.0, 15.5), (0.0, 11.5), (-3.0, 0.0))

HEAD = """executing
    1 N..... USE_LENGTH_UNITS(CANON_UNITS_MM)
    2 N..... SET_G5X_OFFSET(1, 50.8000, 25.4000, -76.2000, 0.0000, 0.0000, 0.0000)
    3 N..... SET_G92_OFFSET(0.0000, 0.0000, 0.0000, 0.0000, 0.0000, 0.0000)
    4 N..... SET_XY_ROTATION(0.0000)
    5 N..... SET_FEED_REFERENCE(CANON_XYZ)
    6 N..... ON_RESET()
    7 N1     USE_LENGTH_UNITS(CANON_UNITS_INCHES)
"""


def test_number_lines_tags_every_source_line():
    text = "%\nG20\n\nN50 G0 X1\n(comment)\no100 if [1]\n%"
    out = number_lines(text, ("T1 M6",)).splitlines()
    assert out == ["N0 T1 M6", "%", "N2 G20", "", "N4 G0 X1", "N5 (comment)",
                   "N6 o100 if [1]", "%"]


def test_extents_are_machine_coordinates_with_offsets_and_tool_length():
    out = HEAD + """    8 N2     CHANGE_TOOL(1)
    9 N3     USE_TOOL_LENGTH_OFFSET(0.0000 0.0000 1.0000, 0.0000 0.0000 0.0000, 0.0000 0.0000 0.0000)
   10 N4     STRAIGHT_TRAVERSE(1.0000, 1.0000, 0.2500, 0.0000, 0.0000, 0.0000)
   11 N5     STRAIGHT_FEED(1.0000, 1.0000, -0.1000, 0.0000, 0.0000, 0.0000)
"""
    r = parse_canon(out, LIMITS)
    assert r.ok and r.moves == 2 and r.tools == [1]
    # G54 = (2, 1, -3) in; Z machine = program + G54 + tool length 1.
    assert r.extents.lo == pytest.approx([3.0, 2.0, -3.0 + 1.0 - 0.1])
    assert r.extents.hi == pytest.approx([3.0, 2.0, -3.0 + 1.0 + 0.25])
    assert r.passed and "all inside the soft limits" in r.summary()


def test_move_beyond_a_soft_limit_names_axis_and_line():
    out = HEAD + """    8 N7     STRAIGHT_TRAVERSE(0.0000, 0.0000, 3.5000, 0.0000, 0.0000, 0.0000)
    9 N8     STRAIGHT_TRAVERSE(14.0000, 0.0000, 0.0000, 0.0000, 0.0000, 0.0000)
"""
    r = parse_canon(out, LIMITS)
    assert r.ok and not r.passed
    probs = {axis: (line, text) for axis, line, text in r.limit_problems}
    assert probs["Z"][0] == 7 and "above 0.0000" in probs["Z"][1]      # -3 + 3.5 = 0.5
    assert probs["X"][0] == 8 and "15.5" in probs["X"][1]               # 2 + 14 = 16
    assert r.summary().startswith("Beyond travel:")


def test_interpreter_error_reports_the_source_line():
    out = HEAD + """    8 N3     STRAIGHT_FEED(2.0000, 0.0000, 1.0000, 0.0000, 0.0000, 0.0000)
    9 N..... ON_RESET()
executing
bad number format (conversion failed) parsing '-'
N4 G1 X3 Y-
"""
    r = parse_canon(out, LIMITS)
    assert not r.ok and r.error_line == 4
    assert r.summary() == ("Interpreter error, line 4: bad number format (conversion failed) "
                           "parsing '-'")


def test_error_in_the_preamble_has_no_source_line():
    out = HEAD + "executing\nTool number out of range\nN0 T999 M6\n"
    r = parse_canon(out, LIMITS)
    assert not r.ok and r.error_line is None


def test_full_circle_arc_extents_include_quadrants():
    out = HEAD.replace("50.8000, 25.4000, -76.2000", "0.0000, 0.0000, 0.0000") + """\
    8 N2     STRAIGHT_FEED(0.0000, 0.0000, -1.0000, 0.0000, 0.0000, 0.0000)
    9 N3     ARC_FEED(0.0000, 0.0000, 1.0000, 0.0000, 1, -1.0000, 0.0000, 0.0000, 0.0000)
"""
    r = parse_canon(out)
    assert r.extents.lo[:2] == pytest.approx([0.0, -1.0])
    assert r.extents.hi[:2] == pytest.approx([2.0, 1.0])


def test_quarter_arc_cw_only_adds_the_quadrant_it_crosses():
    out = HEAD.replace("50.8000, 25.4000, -76.2000", "0.0000, 0.0000, 0.0000") + """\
    8 N2     STRAIGHT_FEED(0.0000, 1.0000, -1.0000, 0.0000, 0.0000, 0.0000)
    9 N3     ARC_FEED(1.0000, 0.0000, 0.0000, 0.0000, -1, -1.0000, 0.0000, 0.0000, 0.0000)
"""
    r = parse_canon(out)                       # (0,1) -> (1,0) clockwise about origin
    assert r.extents.hi[:2] == pytest.approx([1.0, 1.0])
    assert r.extents.lo[:2] == pytest.approx([0.0, 0.0])


def test_metric_program_offsets_and_moves_convert_once():
    out = """executing
    1 N..... USE_LENGTH_UNITS(CANON_UNITS_MM)
    2 N..... SET_G5X_OFFSET(1, 25.4000, 0.0000, 0.0000, 0.0000, 0.0000, 0.0000)
    3 N1     STRAIGHT_TRAVERSE(25.4000, 0.0000, 0.0000, 0.0000, 0.0000, 0.0000)
"""
    r = parse_canon(out)
    assert r.extents.hi[0] == pytest.approx(2.0)


def test_unavailable_without_linuxcnc(monkeypatch):
    monkeypatch.setattr("machine.program_check.shutil.which", lambda name: None)
    monkeypatch.delenv("EMC2_HOME", raising=False)
    monkeypatch.delenv("LINUXCNC_HOME", raising=False)
    r = check_program("G20\nM2\n", IniFiles(ini_path="/x.ini", linear_units="inch"))
    assert not r.available and not r.passed and "needs LinuxCNC" in r.summary()


def test_axis_counts_only_from_its_first_commanded_line():
    from machine.program_check import axis_words
    prog = "G20\nG0 Z0.25 (X9 in a comment)\nG0 X1 Y1\n"
    words = axis_words(prog)
    assert words == {2: {"Z"}, 3: {"X", "Y"}}
    out = HEAD.replace("50.8000, 25.4000, -76.2000", "0.0000, 0.0000, 0.0000") + """\
    8 N2     STRAIGHT_TRAVERSE(0.0000, 0.0000, 0.2500, 0.0000, 0.0000, 0.0000)
    9 N3     STRAIGHT_TRAVERSE(1.0000, 1.0000, 0.2500, 0.0000, 0.0000, 0.0000)
"""
    r = parse_canon(out, commanded=words)
    assert r.extents.lo == pytest.approx([1.0, 1.0, 0.25])     # assumed X0 Y0 ignored


def test_live_params_patch_the_active_system_and_g92():
    from machine.interface import OffsetTable
    from machine.program_check import live_params
    wcs = [(0.0, 0.0, 0.0)] * 9
    wcs[1] = (1.5, -0.25, -2.0)
    live = [False] * 9
    live[1] = True
    p = live_params(OffsetTable(wcs=tuple(wcs), wcs_live=tuple(live), active_index=1,
                                g92=(0.0, 0.0, 0.5)))
    assert p[5220] == 2.0
    assert (p[5241], p[5242], p[5243]) == (1.5, -0.25, -2.0)      # G55 row
    assert (p[5211], p[5212], p[5213], p[5210]) == (0.0, 0.0, 0.5, 1.0)
    assert 5221 not in p                                          # G54 left to the file
    assert live_params(None) == {}


def test_interpreter_runs_with_a_private_home(monkeypatch, tmp_path):
    """Standalone rs274 truncates and unlinks $HOME/.tool.mmap. Sharing the
    controller's HOME crashed milltask with SIGBUS in SIM, so every check
    runs with HOME set to its own temporary directory."""
    import subprocess
    seen = {}

    def fake_run(args, **kw):
        seen.update(kw)
        seen["tbl_dir"] = os.path.dirname(args[args.index("-t") + 1])
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("machine.program_check.subprocess.run", fake_run)
    check_program("G20\nM2\n", IniFiles(ini_path="/x.ini", linear_units="inch"),
                  rs274="/bin/rs274")
    home = seen["env"]["HOME"]
    assert home != str(tmp_path)
    assert home == seen["cwd"] == seen["tbl_dir"]
    assert seen["env"]["PATH"] == os.environ["PATH"]


def test_first_machine_endpoints_ignore_synthetic_pose():
    result = parse_canon(HEAD + """
    8 N0 STRAIGHT_TRAVERSE(1, 1, 1, 0, 0, 0)
    9 N18 STRAIGHT_TRAVERSE(1, 1, 2, 0, 0, 0)
   10 N19 STRAIGHT_FEED(2, 1, 2, 0, 0, 0)
   11 N20 STRAIGHT_FEED(1, 1, 2, 0, 0, 0)
""", LIMITS)
    assert result.passed
    assert [row[:2] for row in result.first_moves] == [
        (18, "STRAIGHT_TRAVERSE"), (19, "STRAIGHT_FEED")]
    assert result.first_moves[0][2] == pytest.approx((3, 2, -1))
    assert result.first_moves[1][2] == pytest.approx((4, 2, -1))
