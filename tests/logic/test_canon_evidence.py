"""P4.7: incomplete bounds must not produce a passing travel check."""
import pytest

from machine.program_check import parse_canon


HEAD = "1 N1 USE_LENGTH_UNITS(CANON_UNITS_INCHES)\n"
LIMITS = ((0, 10), (0, 10), (-3, 0))
MOVE = "2 N2 STRAIGHT_TRAVERSE(1, 1, -1)\n"


@pytest.mark.parametrize("axis,coords", [("Y", "0, 11, 0"), ("Z", "0, 0, 1")])
def test_single_commanded_axis_limit(axis, coords):
    r = parse_canon(HEAD + f"2 N7 STRAIGHT_TRAVERSE({coords})", LIMITS,
                    commanded={7: {axis}})
    assert not r.passed and not r.extents.empty
    assert [(a, n) for a, n, _ in r.limit_problems] == [(axis, 7)]


@pytest.mark.parametrize("limits", [(), LIMITS[:2], ((0, float("nan")), *LIMITS[1:]),
                                    ((10, 0), *LIMITS[1:]), ((0, 0), *LIMITS[1:])])
def test_no_approval_without_complete_finite_travel(limits):
    r = parse_canon(HEAD + MOVE, limits)
    assert not r.passed and "limit" in r.summary().lower()


@pytest.mark.parametrize("output", ["", "executing\n",
    HEAD + "2 N2 STRAIGHT_FEED(1, 2)",
    HEAD + "2 N2 STRAIGHT_FEED(1, nan, 2, 0, 0, 0)",
    HEAD + "2 N2 STRAIGHT_FEED(1, 1e400, 2, 0, 0, 0)",
    HEAD + "2 N2 SET_G92_OFFSET(1, 2)\n" + MOVE,
    HEAD + "2 N2 ARC_FEED(2, 1, 1, 1, 1, -1)",
    HEAD + MOVE + "3 N3 ARC_FEED(2, 1, 1)",
    HEAD + MOVE + "3 N3 ARC_FEED(2, 1, 1, 1, 0, -1)",
    HEAD + MOVE + "3 N3 USE_LENGTH_UNITS(UNKNOWN)",
])
def test_missing_or_malformed_evidence(output):
    r = parse_canon(output, LIMITS)
    assert not r.passed and "inside" not in r.summary()


def test_valid_z_only_does_not_invent_x_or_y():
    r = parse_canon(HEAD + "2 N7 STRAIGHT_TRAVERSE(12, 11, -1)", LIMITS,
                    commanded={7: {"Z"}})
    assert r.passed and not r.extents.empty
    assert r.extents.lo == [float("inf"), float("inf"), -1]


def test_unknown_xy_before_arc_not_a_swept_path():
    out = HEAD + MOVE + "3 N3 ARC_FEED(2, 1, 1, 1, 1, -1)"
    result = parse_canon(out, LIMITS, commanded={2: {"Z"}, 3: {"X", "Y"}})
    assert not result.passed and "arc" in result.summary().lower()


def test_temporary_pose_and_offset_preserve_small_values(tmp_path, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    from machine.linuxcnc_files import IniFiles, parse_var_file
    from machine.program_check import check_program

    seen = {}

    def capture(args, **kwargs):
        seen["params"] = parse_var_file(Path(args[args.index("-v") + 1]).read_text())
        seen["pose"] = Path(args[-1]).read_text().splitlines()[0]
        return SimpleNamespace(stdout=HEAD + MOVE, stderr="", returncode=0)

    monkeypatch.setattr("machine.program_check.subprocess.run", capture)
    ini = IniFiles(ini_path=str(tmp_path / "sim.ini"), linear_units="inch", limits=LIMITS)
    result = check_program("G20\nM2\n", ini, rs274="fake", params={5221: 0.0000001},
                           pose_in=(1.0000001, 0., -0.0000001))
    assert result.passed
    assert seen["params"][5221] == 0.0000001
    assert "X1.0000001" in seen["pose"] and "Z-0.0000001" in seen["pose"]
