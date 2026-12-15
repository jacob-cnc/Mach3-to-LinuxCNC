"""Offline interpreter review of CAM output files (P4.6/P4.7). Never a controller.

    python tools/check_cam_outputs.py FILE...

Each file goes through the same two checks as the Run tab's gate: LinuxCNC's
standalone rs274 interpreter against the SIM INI (machine/program_check.py)
and the accepted-subset scan (machine/program_subset.py). The setup is
synthetic and fixed, as Codex asked: tool table T1 (length 1.0, D 0.125) and
T2 (length 1.5, D 0.25), G54 at machine X4 Y4 Z-2, start pose machine X1 Y1
Z0, nothing in the spindle. Interpreter errors, travel/arc bounds and subset
findings are reported separately. Needs a LinuxCNC build (rs274 on PATH or
EMC2_HOME). Exit 0 means every file passed, 1 means a blocked file, and
2 means missing arguments or interpreter. SHA-256 covers the supplied bytes.
"""

from __future__ import annotations

from hashlib import sha256
import math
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
    identity = {"file": os.path.basename(path), "sha256": "unreadable"}
    try:
        data = Path(path).read_bytes()
        identity["sha256"] = sha256(data).hexdigest()
        text = data.decode("utf-8").replace("\r\n", "\n")
        if not text.strip() or "\0" in text:
            raise ValueError("empty or NUL-containing CAM output")
    except (OSError, ValueError) as exc:
        return {**identity, "interpreter": f"input error: {exc}", "bounds": "unverified",
                "subset": "not run", "gate": "BLOCK"}
    if len(ini.limits) != 3 or not all(math.isfinite(a) and math.isfinite(b) and a < b
                                       for a, b in ini.limits):
        return {**identity, "interpreter": "missing or invalid XYZ limits", "bounds": "unverified",
                "subset": "not run", "gate": "BLOCK"}
    params = {5220: 1.0, 5221: G54[0], 5222: G54[1], 5223: G54[2]}
    chk = check_program(text, ini, tool=0, tlo_active=False, params=params, pose_in=POSE)
    sub = scan(text, {1, 2}, 0, spindle_tool=0)
    e = chk.extents
    xyz = (e is not None and len(e.lo) == len(e.hi) == 3 and
           all(math.isfinite(a) and math.isfinite(b) and a <= b for a, b in zip(e.lo, e.hi)))
    complete = chk.passed and chk.moves > 0 and xyz
    if not chk.available or not chk.ok:
        interp = chk.summary()
    else:
        interp = f"{chk.moves} moves"
        if not chk.complete:
            interp += " (incomplete: " + "; ".join(chk.notes) + ")"
        if xyz:
            interp += (" | machine X {:.4f}..{:.4f} Y {:.4f}..{:.4f} Z {:.4f}..{:.4f}"
                       .format(e.lo[0], e.hi[0], e.lo[1], e.hi[1], e.lo[2], e.hi[2]))
        else:
            interp += " | missing or invalid XYZ extents"
    bounds = "inside travel" if complete else (
        "; ".join(f"{a} line {n}: {t}" for a, n, t in chk.limit_problems) or "unverified")
    return {**identity, "interpreter": interp, "bounds": bounds,
            "subset": sub.summary(), "gate": "PASS" if complete and sub.ok else "BLOCK"}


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
        # Only synthetic parameters. Never inherit checkout G92 or other SIM state.
        ini = replace(base, tool_table=tbl, parameter_file="")
        rows = [review(p, ini) for p in argv]
    for r in rows:
        print(f"## {r['file']}: {r['gate']}\n- input SHA-256: {r['sha256']}\n- interpreter: {r['interpreter']}\n"
              f"- travel and arc bounds: {r['bounds']}\n- subset: {r['subset']}\n")
    return int(any(r["gate"] != "PASS" for r in rows))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
