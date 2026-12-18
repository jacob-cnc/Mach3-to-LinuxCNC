"""Interpreter check against the real standalone interpreter (rs274).

Needs LinuxCNC on PATH (the SIM runner sources its environment); skipped
elsewhere. Uses a temporary copy of config/sim so the G54 values are known
and nothing in the repository is touched.
"""

import os
import shutil

import pytest

from machine.linuxcnc_files import read_ini
from machine.program_check import check_program, find_rs274

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIM = os.path.join(ROOT, "config", "sim")
TC_DEMO = os.path.join(ROOT, "examples", "demo_tool_change_part.ngc")

pytestmark = pytest.mark.skipif(find_rs274() is None, reason="rs274 (LinuxCNC) not installed")


def sim_copy(tmp_path, g54):
    for name in ("industry-mill-sim.ini", "tool.tbl"):
        shutil.copy(os.path.join(SIM, name), tmp_path / name)
    params = {5220: 1.0, 5221: g54[0], 5222: g54[1], 5223: g54[2]}
    (tmp_path / "sim.var").write_text(
        "".join(f"{k}\t{v:.6f}\n" for k, v in sorted(params.items())))
    return read_ini(str(tmp_path / "industry-mill-sim.ini"))


def text(path):
    with open(path) as f:
        return f.read()


def test_demo_with_tool_change_passes_inside_travel(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    before = (tmp_path / "sim.var").read_text()
    r = check_program(text(TC_DEMO), ini)
    assert r.passed, r.summary()
    assert r.tools == [1]
    # T1 is 1.0 in long: Z machine = program + G54 Z + 1.0.
    assert r.extents.hi[2] == pytest.approx(0.25 - 2.5 + 1.0)
    assert r.extents.lo[2] == pytest.approx(-0.05 - 2.5 + 1.0)
    assert r.extents.lo[0] == pytest.approx(2.25) and r.extents.hi[0] == pytest.approx(3.75)
    assert r.extents.lo[1] == pytest.approx(2.0) and r.extents.hi[1] == pytest.approx(3.0)
    assert (tmp_path / "sim.var").read_text() == before        # controller file untouched


def test_work_zero_too_high_is_caught_on_the_retract_line(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -0.5))
    r = check_program(text(TC_DEMO), ini)
    assert r.ok and not r.passed
    axis, line, msg = r.limit_problems[0]
    assert axis == "Z" and line == 8 and "above 0.0001" in msg      # G0 Z0.25; SIM MAX_LIMIT 0.0001 (352a41e)


def test_spindle_tool_and_length_are_assumed_from_the_controller(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    r = check_program("G20 G90\nG0 X0 Y0 Z0.5\nM2\n", ini, tool=1, tlo_active=True)
    assert r.passed and r.extents.hi[2] == pytest.approx(0.5 - 2.5 + 1.0)


def test_syntax_error_reports_its_line(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    r = check_program("G20 G90\nG0 X1\n(ok)\nG1 X3 Y- F10\nM2\n", ini)
    assert not r.ok and r.error_line == 4 and r.error


def test_metric_program_and_x_overtravel(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    r = check_program("G21 G90\nG0 Z-10\nG0 X350\nM2\n", ini)   # 2 + 13.78 = 15.78 > 15.5
    assert r.ok and [(a, ln) for a, ln, _ in r.limit_problems] == [("X", 3)]


def test_subroutines_and_loops_are_followed(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    prog = ("G20 G90\n#1 = 0\no100 while [#1 LT 3]\nG0 X[#1 * 5]\n#1 = [#1 + 1]\n"
            "o100 endwhile\nM2\n")
    r = check_program(prog, ini)
    assert r.ok and r.extents.hi[0] == pytest.approx(2.0 + 10.0) and r.passed


def test_live_offsets_override_a_stale_parameter_file(tmp_path):
    """LinuxCNC rewrites the parameter file late; the live G54 wins."""
    ini = sim_copy(tmp_path, (2.0, 2.0, -0.5))               # stale: would fail
    live = {5220: 1.0, 5221: 2.0, 5222: 2.0, 5223: -2.5}
    r = check_program(text(TC_DEMO), ini, params=live)
    assert r.passed, r.summary()
    assert "5223\t-0.500000" in (tmp_path / "sim.var").read_text()   # file untouched


def test_real_start_pose_counts_from_the_first_line(tmp_path):
    """With the pose known, a first Z-only move keeps the real X/Y."""
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    r = check_program(text(TC_DEMO), ini, pose_in=(8.0, 6.0, -0.5))
    assert r.passed, r.summary()
    assert r.extents.hi[0] == pytest.approx(8.0) and r.extents.hi[1] == pytest.approx(6.0)
    assert r.extents.hi[2] == pytest.approx(-0.5)                 # the start itself


def test_g18_arc_is_incomplete_not_a_pass(tmp_path):
    ini = sim_copy(tmp_path, (2.0, 2.0, -2.5))
    r = check_program("G20 G90 G17\nG0 X1 Y1 Z0\nG18 G2 X2 Z0 I0.5 K0 F10\nM2\n", ini,
                      pose_in=(0.0, 0.0, 0.0))
    assert r.ok and not r.complete and not r.passed and r.summary().startswith("Incomplete")
