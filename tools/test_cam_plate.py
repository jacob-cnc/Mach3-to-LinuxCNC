"""Independent geometry checks for the stored P4.6 drawings."""
import math
from hashlib import sha256
from itertools import product
import json
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "docs" / "cam"


def entities(unit, scale):
    lines = (ROOT / f"plate-{unit}.dxf").read_text(encoding="ascii").splitlines()
    pairs = list(zip(lines[::2], lines[1::2], strict=True))
    assert pairs[-2:] == [("0", "ENDSEC"), ("0", "EOF")]
    result = []
    for code, value in pairs[pairs.index(("2", "ENTITIES"))+1:-2]:
        if code == "0":
            result.append({0: value})
        else:
            result[-1][int(code)] = value if code == "8" else round(float(value)/(1 if code in ("50", "51") else scale), 9)
    return result


class Plate(unittest.TestCase):
    def test_retained_program_bytes(self):
        free = ROOT / "freecad"
        names = {f"plate-{unit}-v{revision}-G{post}.txt"
                 for unit, revision, post in product(("inch", "mm"), (1, 2), (20, 21))}
        generic = json.loads((free / "generic.json").read_text())
        self.assertEqual(set(generic), names)
        self.assertEqual({p.name for p in (free / "generic").glob("*.txt")}, names)
        for subdir, newline in (("reconciled", b"\n"), ("reconciled/windows", b"\r\n")):
            folder = free / subdir
            lines = (folder / "SHA256SUMS").read_text().splitlines()
            self.assertEqual(len(lines), len(names))
            manifest = dict(row.split("  ")[::-1] for row in lines)
            self.assertEqual(set(manifest), names)
            self.assertEqual({p.name for p in folder.glob("*.txt")}, names)
            for name in sorted(names):
                with self.subTest(directory=subdir, case=name):
                    raw = (free / "generic" / name).read_bytes()
                    self.assertEqual(sha256(raw).hexdigest(), generic[name]["review_sha256"])
                    edited = (folder / name).read_bytes()
                    self.assertEqual(sha256(edited).hexdigest(), manifest[name])
                    self.assertEqual(edited, (b"(offline revision review)\n" + raw).replace(b"\n", newline))

    def test_retained_purecut_bytes(self):
        root = ROOT / "purecut"
        expected = json.loads((root / "controlled.json").read_text())
        paths = sorted((root / "controlled").glob("*.txt"))
        self.assertEqual({p.name for p in paths}, {
            f"plate-mm-v{revision}-G{post}-expanded.txt"
            for revision, post in product((1, 2), (20, 21))})
        for path in paths:
            with self.subTest(case=path.name):
                self.assertEqual(sha256(path.read_bytes()).hexdigest(), expected[path.name]["sha256"])

    def test_equivalence(self):
        self.assertEqual(entities("inch", 1), entities("mm", 25.4))

    def test_features(self):
        items = entities("inch", 1)
        self.assertEqual(len(items), 20)
        holes = [(e[10], e[20], e[40]) for e in items if e[0] == "CIRCLE" and e[8] == "DRILL"]
        self.assertCountEqual(holes, [(x, y, .125) for x in (-1.125, 1.125) for y in (-.625, .625)])
        for layer, x, y, r in [("PROFILE", 1.5, 1, .25), ("POCKET", .75, .375, .125)]:
            ends = Counter()
            group = [e for e in items if e[8] == layer]
            self.assertEqual(Counter(e[0] for e in group), {"LINE": 4, "ARC": 4})
            for e in group:
                if e[0] == "LINE":
                    ends.update([(e[10], e[20]), (e[11], e[21])])
                else:
                    self.assertEqual((e[40], e[51]-e[50]), (r, 90))
                    for a in (e[50], e[51]):
                        ends[(e[10]+r*round(math.cos(math.radians(a))), e[20]+r*round(math.sin(math.radians(a))))] += 1
            self.assertEqual(ends, Counter({(i*u, j*v): 2 for i in (-1, 1) for j in (-1, 1)
                                           for u, v in [(x-r, y), (x, y-r)]}))
