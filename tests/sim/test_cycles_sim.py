"""Drilling cycles: the offline preview/mock expansion (machine/gcode_sim.py)
must draw the same moves LinuxCNC's own interpreter makes (Jacob, 2026-12-17:
the CAM emits native G73/G81/G82/G83).

Runs the standalone interpreter (rs274) on a temporary copy of config/sim with
G54 at zero and no tool, and compares every STRAIGHT_TRAVERSE / STRAIGHT_FEED
end point (zero-length moves dropped) with the preview's moves. Skipped where
LinuxCNC is not installed.
"""

import os
import re
import shutil
import subprocess

import pytest

from machine.gcode_sim import read_program
from machine.linuxcnc_files import read_ini
from machine.program_check import checker_env, find_rs274

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIM = os.path.join(ROOT, "config", "sim")

pytestmark = pytest.mark.skipif(find_rs274() is None, reason="rs274 (LinuxCNC) not installed")

_CALL = re.compile(r"(STRAIGHT_TRAVERSE|STRAIGHT_FEED)\(([^)]*)\)")

PROGRAMS = {
    "g81_g98_repeats": "G20 G17 G90 G94 G54 G98\nG0 X0 Y0 Z0.5\nF8\n"
                       "G81 X1 Y1 Z-0.25 R0.1\nX2\nY2\nG80\nG0 Z1\nM2\n",
    "g99_from_below_r": "G20 G17 G90 G94 G54 G99\nG0 X0 Y0 Z0.05\nF8\n"
                        "G81 X1 Y1 Z-0.2 R0.1\nX1.5\nG80\nM2\n",
    "g82_dwell": "G20 G17 G90 G94 G54 G98\nG0 X0 Y0 Z0.5\nF8\n"
                 "G82 X1 Y1 Z-0.25 R0.1 P0.5\nX2\nG80\nM2\n",
    "g83_pecks": "G20 G17 G90 G94 G54 G98\nG0 X0 Y0 Z0.5\nF8\n"
                 "G83 X1 Y1 Z-0.25 R0.1 Q0.1\nX2\nG80\nM2\n",
    "g83_uneven_last_peck": "G20 G17 G90 G94 G54 G99\nG0 X0 Y0 Z0.5\nF8\n"
                            "G83 X1 Y1 Z-0.33 R0.05 Q0.07\nG80\nM2\n",
    "g73_chip_break": "G20 G17 G90 G94 G54 G99\nG0 X0 Y0 Z0.5\nF8\n"
                      "G73 X1 Y1 Z-0.3 R0.1 Q0.08\nX2\nG80\nM2\n",
    "metric_g83": "G21 G17 G90 G94 G54 G98\nG0 X0 Y0 Z12\nF200\n"
                  "G83 X25 Y25 Z-6.5 R2.5 Q2\nX40\nG80\nM2\n",
}


def interpreter_moves(tmp_path, text):
    for name in ("industry-mill-sim.ini", "tool.tbl"):
        shutil.copy(os.path.join(SIM, name), tmp_path / name)
    (tmp_path / "sim.var").write_text("5220\t1.000000\n")
    ini = read_ini(str(tmp_path / "industry-mill-sim.ini"))
    prog = tmp_path / "p.ngc"
    prog.write_text(text)
    out = subprocess.run([find_rs274(), "-i", ini.ini_path, "-t", str(tmp_path / "tool.tbl"),
                          "-v", str(tmp_path / "sim.var"), "-g", str(prog)],
                         cwd=tmp_path, capture_output=True, text=True, timeout=30,
                         stdin=subprocess.DEVNULL, env=checker_env(str(tmp_path)))
    scale = 1.0
    here = (0.0, 0.0, 0.0)
    moves = []
    for line in out.stdout.splitlines():
        if "USE_LENGTH_UNITS(CANON_UNITS_MM)" in line:
            scale = 1 / 25.4
        elif "USE_LENGTH_UNITS(CANON_UNITS_INCHES)" in line:
            scale = 1.0
        m = _CALL.search(line)
        if not m:
            continue
        end = tuple(float(v) * scale for v in m.group(2).split(",")[:3])
        if max(abs(a - b) for a, b in zip(end, here)) > 1e-9:
            moves.append(("rapid" if m.group(1) == "STRAIGHT_TRAVERSE" else "feed", end))
        here = end
    assert out.returncode == 0, out.stdout[-2000:] + out.stderr[-2000:]
    return moves


def preview_moves(text):
    out = []
    for b in read_program(text):
        assert not b.unsupported, (b.line, b.unsupported)
        out += [(m.kind, m.end) for m in b.moves]
    return out


@pytest.mark.parametrize("name", sorted(PROGRAMS))
def test_preview_matches_linuxcnc_cycle_expansion(tmp_path, name):
    text = PROGRAMS[name]
    real = interpreter_moves(tmp_path, text)
    drawn = preview_moves(text)
    assert [k for k, _ in drawn] == [k for k, _ in real], (drawn, real)
    for (_, a), (_, b) in zip(drawn, real):
        assert a == pytest.approx(b, abs=1e-5), (drawn, real)
