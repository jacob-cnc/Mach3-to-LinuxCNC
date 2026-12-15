"""Reduce the Windows importer trial outputs to millimeter bounding boxes."""
import json
import math
from pathlib import Path
import sys


def purecut(shape):
    profile = shape["profile"]
    assert profile["closed"]
    start = profile["start"]
    segments = profile["segments"]
    if segments[0]["type"] == "circle":
        c = segments[0]["center"]
        x, y = c["x"], c["y"]
        r = math.hypot(start["x"] - x, start["y"] - y)
        return [x-r, y-r, x+r, y+r]
    # The fixture's four quarter-arcs have extrema at their endpoints.
    assert [s["type"] for s in segments].count("arc") == 4
    points = [start] + [s["to"] for s in segments]
    return [op(p[k] for p in points) for op in (min, max) for k in "xy"]


def collect(folder):
    results = {}
    for unit in ("inch", "mm"):
        result = json.loads((folder / (unit + ".json")).read_text(encoding="utf8"))
        assert not result["warnings"]
        results["PureCutCNC " + unit] = [purecut(s) for s in result["shapes"]]
    for line in (folder / "scaled-report.txt").read_text().splitlines()[1:]:
        if line.startswith(("inch ", "mm ")):
            boxes = results["FreeCAD " + line.split()[0]] = []
        else:
            assert line.startswith("True BoundBox (")
            x, y, z, a, b, c = map(float, line.split("(")[1].rstrip(")").split(","))
            assert z == c == 0
            boxes.append([x, y, a, b])
    return {k: sorted([[round(n, 8) for n in box] for box in v]) for k, v in results.items()}


def verify(results):
    target = [[-38.1, -25.4, 38.1, 25.4], [-19.05, -9.525, 19.05, 9.525]]
    for x in (-28.575, 28.575):
        for y in (-15.875, 15.875):
            target.append([round(x-3.175, 8), round(y-3.175, 8),
                           round(x+3.175, 8), round(y+3.175, 8)])
    for app in ("PureCutCNC", "FreeCAD"):
        for unit in ("inch", "mm"):
            if results[app + " " + unit] != sorted(target):
                raise ValueError(f"{app} {unit} bounds mismatch")


if __name__ == "__main__":
    path = Path(__file__).with_name("import-bounds.json")
    if len(sys.argv) == 2:
        data = collect(Path(sys.argv[1]))
        verify(data)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    verify(json.loads(path.read_text()))
    print("Four import results match the six reference boxes in mm")
