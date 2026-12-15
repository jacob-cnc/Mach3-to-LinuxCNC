"""Compare the retained PureCut plate posts only. No controller or interpreter."""
from bisect import bisect_right
from cmath import phase, exp
from hashlib import sha256
import json
from math import tau, ceil
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "docs/cam/purecut"


class PathXY:
    def __init__(self, point, depth):
        self.entry = point
        self.depth = depth
        self.end = point
        self.stops = [0.0]
        self.parts = []

    def append(self, end, feed, code, offset):
        start = self.end
        angle = 0
        if code in ("G2", "G3"):
            if not offset or start == end:
                raise ValueError("unsupported arc")
            radius = abs(offset)
            delta = end - start - offset
            if abs(abs(delta) - radius) > 0.01:
                raise ValueError("inconsistent radius")
            sign = 1 if code == "G3" else -1
            angle = sign * ((sign * phase(delta / -offset)) % tau)
            length = radius * abs(angle)
        else:
            length = abs(end - start)
        if length <= 0 or feed <= 0:
            raise ValueError("invalid segment")
        self.parts.append((start, end, offset, angle, feed))
        self.stops.append(self.stops[-1] + length)
        self.end = end

    def at(self, fraction):
        if fraction == 1 or not self.parts:
            return self.end
        distance = self.stops[-1] * fraction
        i = bisect_right(self.stops, distance) - 1
        t = (distance - self.stops[i]) / (self.stops[i+1] - self.stops[i])
        start, end, offset, angle, _ = self.parts[i]
        if angle:
            return start + offset * (1 - exp(1j * angle * t))
        return start + (end - start) * t

    def nearest(self, point):
        best = abs(point - self.entry)
        for start, end, offset, angle, _ in self.parts:
            best = min(best, abs(point - start), abs(point - end))
            if angle:
                radial = point - start - offset
                sign = 1 if angle > 0 else -1
                if (sign * phase(radial / -offset)) % tau <= abs(angle):
                    best = min(best, abs(abs(radial) - abs(offset)))
                best = min(best, abs(point - start - offset * (1 - exp(1j * angle))))
            else:
                t = ((point - start) / (end - start)).real
                if 0 < t < 1:
                    best = min(best, abs(point - start - t * (end - start)))
        return best

    def feed_changes(self):
        previous = None
        for distance, part in zip(self.stops[:-1], self.parts, strict=True):
            if part[-1] != previous:
                yield distance, part[-1]
                previous = part[-1]


def paths(version, unit, scaled=None):
    name = f"plate-mm-v{version}-G{unit}-expanded.txt"
    if scaled is not None and unit == 20:
        data = (scaled / name).read_bytes()
        expected = json.loads((ROOT / "stages.json").read_text())["scaled"][name]
    else:
        data = (ROOT / "controlled" / name).read_bytes()
        expected = json.loads((ROOT / "controlled.json").read_text())[name]["sha256"]
    if sha256(data).hexdigest() != expected:
        raise ValueError("unreviewed post")
    scale = 25.4 if unit == 20 else 1
    result = []
    feed = entry = op = path = None
    for line in data.decode().splitlines():
        if line.startswith("( Operation"):
            op = line.split()[3]
        if not re.match(r"^G[0123] ", line):
            continue
        code, *words = line.split()
        v = {word[0]: float(word[1:]) * scale for word in words}
        feed = v.get("F", feed)
        if code == "G0":
            path = None
            if "X" in v:
                entry = complex(v["X"], v["Y"])
            continue
        xy = complex(v["X"], v["Y"])
        if path is None:
            if code != "G1" or entry != xy:
                raise ValueError("expected vertical entry")
            path = PathXY(xy, v["Z"])
            result.append((op, path))
        else:
            if v.get("Z", path.depth) != path.depth:
                raise ValueError("nonplanar cut")
            path.append(xy, feed, code, complex(v.get("I", 0), v.get("J", 0)))
    return result


def compare(version, scaled=None):
    for (op, inch), (other, mm) in zip(paths(version, 20, scaled), paths(version, 21), strict=True):
        if op != other:
            raise ValueError("operation mismatch")
        a, b = inch.stops[-1], mm.stops[-1]
        steps = max(1, ceil(max(a, b) / 0.01))
        separation, fraction = max((abs(inch.at(i/steps) - mm.at(i/steps)), i/steps)
                                   for i in range(steps+1))
        witness = mm.nearest(inch.at(fraction))
        changes = list(zip(inch.feed_changes(), mm.feed_changes(), strict=True))
        if any(abs(x-y) > 0.0001 for (_, x), (_, y) in changes):
            raise ValueError("different planar feed rates")
        shift = max((abs(x-y) for (x, _), (y, _) in changes), default=0)
        yield (op, mm.depth, abs(inch.depth-mm.depth), len(inch.parts), len(mm.parts),
               a, b, abs(inch.entry-mm.entry), separation, witness, shift)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scaled", type=Path, help="temporary directory from stages.mjs")
    args = parser.parse_args()
    if args.scaled:
        print("Diagnostic only. G20 uses scaled metric engine moves.")
    print("revision operation metric_depth_mm depth_delta_mm inch_segments metric_segments "
          "inch_length_mm metric_length_mm entry_delta_mm paired_delta_mm nearest_mm feed_change_delta_mm")
    for version in (1, 2):
        for row in compare(version, args.scaled):
            print(version, *(round(x, 7) if isinstance(x, float) else x for x in row))
