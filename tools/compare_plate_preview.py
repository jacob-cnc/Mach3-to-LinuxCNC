"""Compare retained plate plots against LinuxCNC 2.9.4 canonical output, offline."""
from hashlib import sha256
from math import hypot, isfinite
from pathlib import Path
import re
import sys

CAM = Path(__file__).resolve().parents[1] / "docs/cam"
MOVES = {"STRAIGHT_TRAVERSE": "rapid", "STRAIGHT_FEED": "feed", "ARC_FEED": "arc"}


def compare(path, log, reader):
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    if f"{path.name} {digest} True Interpreter OK: 131 moves" not in log:
        raise ValueError(f"Missing successful interpreter record for {path.name}")
    rows = []
    scale = None
    for line in log.splitlines():
        if not line.startswith(path.name + " "):
            continue
        match = re.fullmatch(r"\s*\d+ N([.0-9]+)\s+(\w+)\((.*)\)", line[len(path.name):])
        if not match:
            if line.startswith(f"{path.name} {digest} True "):
                continue
            raise ValueError(line)
        n, op, args = match.groups()
        if op == "USE_LENGTH_UNITS":
            scale = {"CANON_UNITS_INCHES": 1., "CANON_UNITS_MM": 1 / 25.4}[args]
            continue
        rows.append((int(n), MOVES[op], [float(x) for x in args.split(",")], scale))
    if len(rows) != 131:
        raise ValueError("Incomplete canonical trace")
    text = data.decode()
    blocks = reader.read_program(text)
    raw = reader.line_segments(blocks)
    if [(k, p) for k, p, _ in raw] != reader.path_polyline(blocks):
        raise ValueError("Run and Edit plots disagree")
    # The standalone fixture has G54 X3 Y3 and starts at machine X0 Y0.
    aligned = reader.line_segments(reader.read_program(text, start=(-3., -3., 0.)))
    if len(raw) != len(rows) or len(aligned) != len(rows):
        raise ValueError("Motion count differs")
    errors, arcs, assumed = [], 0, []
    for (n, kind, v, scale), (k, pts, line), (_, original, _) in zip(rows, aligned, raw):
        if (n, kind) != (line, k) or not all(map(isfinite, v)):
            raise ValueError(f"Motion mismatch at {n}")
        end = tuple(v[i] * scale for i in (0, 1, 5 if kind == "arc" else 2))
        tol = 0.00005 * scale + 1e-10
        delta = max(abs(a-b) for a, b in zip(end, pts[-1]))
        if not isfinite(delta) or delta > tol:
            raise ValueError(f"{path.name} line {n} endpoint {end} vs {pts[-1]}")
        errors.append(delta)
        if original != pts:
            assumed.append(n)
        if kind == "arc":
            arcs += 1
            x, y = v[2] * scale, v[3] * scale
            radii = [hypot(p[0]-x, p[1]-y) for p in pts]
            # Two radii measured from a rounded XY centre can differ by
            # 2*sqrt(2) last-place half steps plus post coordinate rounding.
            if max(radii)-min(radii) > 3 * tol + 0.000002:
                raise ValueError(f"Arc centre mismatch at {n}")
            for a, b in zip(pts, pts[1:]):
                if ((a[0]-x)*(b[1]-y) - (a[1]-y)*(b[0]-x))*v[4] <= 0:
                    raise ValueError(f"Arc direction mismatch at {n}")
    print(path.name, len(rows), "moves", arcs, "arcs, max endpoint delta in",
          f"{max(errors):.9f}", "origin-dependent lines", assumed)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from machine import gcode_sim
    log = (CAM / "preview-130.txt").read_text(encoding="utf8")
    for model in ("inch", "mm"):
        for units in (20, 21):
            compare(CAM / f"freecad/reconciled/plate-{model}-v2-G{units}.txt", log, gcode_sim)
