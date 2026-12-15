"""Offline regression checks for retained PureCutCNC plate geometry."""
from math import ceil, sqrt
import unittest

from compare_purecut import PathXY, compare, paths


class Comparison(unittest.TestCase):
    def test_quarter_arcs(self):
        for code, end in (("G2", -1j), ("G3", 1j)):
            path = PathXY(1, 0)
            path.append(end, 1, code, -1)
            self.assertAlmostEqual(abs(path.at(.5) - (1 + end) / sqrt(2)), 0)
            self.assertAlmostEqual(path.nearest(2 * path.at(.5)), 1)
            self.assertAlmostEqual(path.nearest(-end), sqrt(2))

    def test_line_and_nonplanar_radius_guard(self):
        path = PathXY(0, 0)
        path.append(3, 1, "G1", 0)
        self.assertEqual(path.nearest(2 + 4j), 4)
        self.assertEqual(path.nearest(6), 3)
        with self.assertRaises(ValueError):
            path.append(8, 1, "G2", 1)

    def test_revisions(self):
        for version in (1, 2):
            rows = list(compare(version))
            self.assertEqual(len(rows), 5 + version)
            self.assertEqual([r[0] for r in rows], ["pocket"] * version + ["drilling"] * 4 +
                             ["edge_route_outside"])
            for row in rows:
                self.assertLess(row[2], .00001)
                self.assertLess(row[10], .00005)
                if row[0] == "drilling":
                    self.assertEqual(row[7:10], (0, 0, 0))
                if row[0] == "pocket":
                    self.assertGreater(row[9], .055)
                    self.assertLess(row[9], .065)
            self.assertAlmostEqual(rows[-1][7], .0043851, places=6)

    def test_nearest_against_dense_samples(self):
        for _, inch in paths(2, 20)[:2]:
            index = 0 if inch.depth > -3.5 else 1
            mm = paths(2, 21)[index][1]
            n = ceil(max(inch.stops[-1], mm.stops[-1]) / .01)
            t = max(range(n+1), key=lambda k: abs(inch.at(k/n) - mm.at(k/n))) / n
            point = inch.at(t)
            # The nearest sampled point can be farther by up to half the sample pitch.
            count = ceil(mm.stops[-1] / .002)
            sampled = min(abs(point - mm.at(i/count)) for i in range(count+1))
            self.assertGreater(sampled, .055)
            self.assertAlmostEqual(sampled, mm.nearest(point), delta=.0011)
