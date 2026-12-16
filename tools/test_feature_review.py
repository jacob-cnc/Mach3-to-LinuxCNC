import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import feature_review as f


def encode(rows):
    stream = io.StringIO()
    csv.writer(stream).writerows(rows)
    return stream.getvalue().encode()


class FeatureReview(unittest.TestCase):
    def setUp(self):
        self.plan = encode([f.PLAN, ["width", "in", "1", ".99", "1.01"]])
        self.program = b"(synthetic review only)\n"
        ids = [f.digest(self.plan), f.digest(self.program)]
        self.rows = [f.DATA, ["initial", "width", "in", "1", "1.002", ".999", "1.009",
                              ".001", "first", *ids],
                     ["restart", "width", "mm", "25.4", "25.4", "?", "25.654",
                      ".0254", "second", *ids]]

    def report(self):
        return f.compare(self.plan, encode(self.rows), *([self.program] * 3))

    def test_signed_deltas_and_boundary(self):
        report = self.report()
        self.assertEqual(report["acceptance"], "unassessed")
        row = report["features"][0]
        self.assertEqual(row["initial"]["step"]["indicated"]["in"], "-3/1000")
        self.assertEqual(row["initial"]["error"]["part"]["in"], "9/1000")
        self.assertEqual(row["restart_minus_initial"]["part"]["in"], "1/1000")
        self.assertIsNone(row["restart_minus_initial"]["indicated"])
        self.assertIsNone(row["restart"]["step"]["part"])
        self.assertEqual(row["restart"]["missing"], ["indicated"])
        self.assertEqual(row["initial"]["interval"], "contained")
        self.assertEqual(row["restart"]["interval"], "crosses boundary")
        change = row["part_change_interval"]
        self.assertEqual(change["lower"]["in"], "-1/1000")
        self.assertEqual(change["upper"]["mm"], "381/5000")
        self.assertTrue(change["includes_zero"])

    def test_part_change_interval(self):
        for part, uncertainty, includes in [
                ("1.011", ".001", True), ("1.012", ".001", False),
                ("1.006", ".001", False), ("1.009", "0", True),
                ("?", ".001", None), ("1.011", "?", None)]:
            with self.subTest(part=part, uncertainty=uncertainty):
                self.rows[2][2:8] = ["in", "1", "1", "?", part, uncertainty]
                change = self.report()["features"][0]["part_change_interval"]
                if includes is None:
                    self.assertIsNone(change)
                else:
                    self.assertIs(change["includes_zero"], includes)

    def test_outside_unknown(self):
        for value, u, result in [("24", ".1", "outside"), ("26", ".1", "outside"),
                                 ("?", ".1", "unknown"), ("25.4", "?", "unknown")]:
            self.rows[2][6:8] = [value, u]
            self.assertEqual(self.report()["features"][0]["restart"]["interval"], result)

    def test_changed_inputs(self):
        args = [self.plan, encode(self.rows), *([self.program] * 3)]
        for i in (0, 2, 3, 4):
            changed = args.copy()
            changed[i] = changed[i].replace(b".99", b".98") if i == 0 else b"changed"
            with self.assertRaises(ValueError):
                f.compare(*changed)
        with self.assertRaisesRegex(ValueError, "Changed plan or program"):
            f.compare(*args[:2], *([b"other"] * 3))

    def test_bad_rows(self):
        for i, value in [(0, "initial"), (1, "depth"), (2, "cm"), (3, "NaN"),
                         (4, ""), (5, "1e99"), (7, "-.1"), (8, ""), (9, "0"), (10, "0")]:
            with self.subTest(i=i):
                before = self.rows[2][i]
                self.rows[2][i] = value
                with self.assertRaises(ValueError):
                    self.report()
                self.rows[2][i] = before
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "Missing observation"):
            self.report()

    def test_bad_plan(self):
        row = ["width", "mm", "5", "4", "6"]
        for entries in ([], [row, row], [[*row[:2], "3", "4", "6"]]):
            with self.assertRaises(ValueError):
                f.limits(encode([f.PLAN, *entries]))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan, sheet, job = (Path(tmp) / n for n in ("plan", "sheet", "job"))
            def invoke(*args):
                with patch.object(sys, "argv", ["feature_review.py", str(plan), *map(str, args)]):
                    f.main()
            invoke("--template")
            self.assertEqual(len(plan.read_text().splitlines()), 1 + len(f.FEATURES))
            job.write_bytes(self.program)
            plan.write_bytes(self.plan)
            invoke("--sheet", sheet, job)
            with sheet.open(newline="") as stream:
                rows = list(csv.reader(stream))
            self.assertEqual(len(rows), 3)
            for actual, example in zip(rows[1:], self.rows[1:]):
                self.assertEqual(actual[-2:], example[-2:])
                actual[2:-2] = example[2:-2]
            sheet.write_bytes(encode(rows))
            with patch("sys.stdout", new_callable=io.StringIO) as output:
                invoke("--compare", sheet, job, job, job)
                self.assertEqual(json.loads(output.getvalue()), self.report())
            with patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit):
                invoke("--sheet", sheet, job)
            self.assertEqual(sheet.read_bytes(), encode(rows))
