"""Offline interpreter review of CAM output files (P4.6/P4.7). Never a controller.

    python tools/check_cam_outputs.py FILE...

Each file goes through the same two checks as the Run tab's gate: LinuxCNC's
standalone rs274 interpreter against the SIM INI (machine/program_check.py)
and the accepted-subset scan (machine/program_subset.py). The setup is
synthetic and fixed, as Codex asked: tool table T1 (length 1.0, D 0.125) and
T2 (length 1.5, D 0.25), G54 at machine X4 Y4 Z-2, start pose machine X1 Y1
Z0, nothing in the spindle. Interpreter errors, travel/arc bounds and subset
findings are reported separately. Needs a LinuxCNC build (rs274 on PATH or
EMC2_HOME).
"""

from __future__ import annotations

import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from machine.linuxcnc_files import read_ini  # noqa: E402
from machine.program_check import check_program, find_rs274  # noqa: E402
from machine.program_subset import scan  # noqa: E402

TOOLS = "T1 P1 D0.125 Z+1.0 ;synthetic T1\nT2 P2 D0.25 Z+1.5 ;synthetic T2\n"
G54 = (4.0, 4.0, -2.0)
POSE = (1.0, 1.0, 0.0)


def review(path: str, ini) -> dict:
    data = Path(path).read_bytes()
    text = data.decode("utf-8", errors="replace").replace("\r\n", "\n")
    params = {5220: 1.0, 5221: G54[0], 5222: G54[1], 5223: G54[2]}
    chk = check_program(text, ini, tool=0, tlo_active=False, params=params, pose_in=POSE)
    sub = scan(text, {1, 2}, 0, spindle_tool=0)
    if not chk.available or not chk.ok:
        interp = chk.summary()
    else:
        e = chk.extents
        interp = (f"OK, {chk.moves} moves" + ("" if chk.complete else
                                              " (incomplete: " + "; ".join(chk.notes) + ")"))
        if e is not None:
            interp += (" | machine X {:.4f}..{:.4f} Y {:.4f}..{:.4f} Z {:.4f}..{:.4f}"
                       .format(e.lo[0], e.hi[0], e.lo[1], e.hi[1], e.lo[2], e.hi[2]))
    bounds = "inside travel" if chk.ok and not chk.limit_problems else (
        "; ".join(f"{a} line {n}: {t}" for a, n, t in chk.limit_problems) or "-")
    return {"file": os.path.basename(path), "interpreter": interp, "bounds": bounds,
            "subset": sub.summary(), "gate": "PASS" if chk.passed and sub.ok else "BLOCK"}


def main(argv: list) -> int:
    if not argv:
        print(__doc__)
        return 2
    if not find_rs274():
        print("rs274 not found: source LinuxCNC's rip-environment first")
        return 2
    base = read_ini(str(ROOT / "config/sim/industry-mill-sim.ini"))
    with tempfile.TemporaryDirectory(prefix="cam-review-") as tmp:
        tbl = os.path.join(tmp, "tool.tbl")
        Path(tbl).write_text(TOOLS)
        ini = replace(base, tool_table=tbl)
        rows = [review(p, ini) for p in argv]
    for r in rows:
        print(f"## {r['file']}: {r['gate']}\n- interpreter: {r['interpreter']}\n"
              f"- travel and arc bounds: {r['bounds']}\n- subset: {r['subset']}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
