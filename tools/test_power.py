"""Regression tests for the Review G E07 distribution schedule."""
import csv
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware/schematics"
spec = importlib.util.spec_from_file_location("power", ROOT / "power.py")
power = importlib.util.module_from_spec(spec)
spec.loader.exec_module(power)


class PowerTest(unittest.TestCase):
    def setUp(self):
        with (ROOT / "paths.csv").open(encoding="utf-8-sig") as f:
            self.rows = list(csv.reader(f))[1:]

    def test_counts(self):
        spare = power.check(self.rows)
        self.assertEqual(sum(len(r)*(n+1) for r, n in power.BUSES.values()), 90)
        self.assertEqual(sum(t in power.BUSES for t, pin in spare), 26)
        self.assertEqual({p for t, p in spare if t in power.PSU}, {"TB2.2", "TB2.4"})

    def test_reject_changed_assignments(self):
        for path, column, value in (("L05", 2, "PS1 3 +5V"), ("I10", 2, "X24B P11"),
                                    ("AC3", 5, "Proposed"), ("AC4N", 2, "XAC L01"),
                                    ("AC4", 3, "QF2 DIN breaker"), ("L03", 3, "F1 inline fuse"),
                                    ("DV1", 3, None), ("L06", 4, "X5 P00")):
            with self.subTest(path=path):
                rows = [row[:] for row in self.rows]
                row = next(r for r in rows if r[1] == path)
                if value is None:
                    rows.remove(row)
                else:
                    row[column] = value
                with self.assertRaises(ValueError):
                    power.check(rows)
