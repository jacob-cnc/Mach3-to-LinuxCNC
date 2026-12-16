import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from linear_limits import HEADER, METRICS, compare, template
from measurement_review import template as readings_template
from test_measurement_review import encode


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class LinearPlan(unittest.TestCase):
    def setUp(self):
        self.plan = [HEADER] + [[axis, "in", "0", "-1", "0", "1"] +
                                ["0.002", "0.0005"] * len(METRICS) for axis in "XYZ"]
        stream = io.StringIO()
        readings_template(stream)
        self.data = list(csv.reader(io.StringIO(stream.getvalue())))
        for row in self.data[1:]:
            target = {"home": 0, "near": -1, "middle": 0, "far": 1}[row[3]]
            row[6:] = ["in", str(target), str(target), "private instrument", "private evidence"]

    def report(self):
        plan = encode(self.plan)
        return compare(plan, digest(plan), encode(self.data))

    def test_mixed_units_and_privacy(self):
        self.plan[1] = ["X", "mm", "0", "-25.4", "0", "25.4"] + ["0.0508", "0.0127"] * 6
        result = self.report()
        self.assertEqual(result["counts"], {"within": 276, "overlap": 0, "outside": 0})
        self.assertEqual(result["acceptance"], "unassessed")
        self.assertEqual(result["raw_sha256"], digest(encode(self.data)))
        self.assertNotIn("private", json.dumps(result))

    def test_signed_restart_and_uncertainty_boundaries(self):
        for axis, value in zip("XYZ", ("-.0015", "-.0025", "-.002501")):
            for row in self.data[1:]:
                if row[:4] == ["restart", "cold", axis, "middle"]:
                    row[8] = value
        report = self.report()
        checks = [c for c in report["checks"] if c["metric"] == "restart"
                  and c["condition"] == "cold" and c["station"] == "middle"
                  and c["approach"] == "positive"]
        self.assertEqual([c["result"] for c in checks], ["within", "overlap", "outside"])
        self.assertEqual(checks[0]["observed"]["in"], "-3/2000")
        self.assertEqual(report["counts"]["outside"], 6)

    def test_home_spread_and_reversal_are_distinct(self):
        self.data[1][8] = ".004"
        for row in self.data[1:]:
            if row[:5] == ["initial", "cold", "Z", "middle", "negative"]:
                row[8] = ".005"
        failures = [c for c in self.report()["checks"] if c["result"] == "outside"]
        self.assertEqual([c["metric"] for c in failures].count("home_spread"), 1)
        reversal, = [c for c in failures if c["metric"] == "reversal"]
        self.assertEqual(reversal["observed"]["in"], "-1/200")

    def test_changed_plan_or_consistently_moved_target(self):
        old = digest(encode(self.plan))
        self.plan[1][6] = "0.1"
        with self.assertRaisesRegex(ValueError, "digest"):
            compare(encode(self.plan), old, encode(self.data))
        for row in self.data[1:]:
            if row[3] == "far":
                row[7] = "2"
        with self.assertRaisesRegex(ValueError, "frozen"):
            self.report()

    def test_invalid_plans(self):
        for field, bad in ((0, "Y"), (1, "cm"), (6, "-1"), (7, ""), (8, "nan")):
            with self.subTest(field=field):
                original = self.plan[1][field]
                self.plan[1][field] = bad
                with self.assertRaises(ValueError):
                    self.report()
                self.plan[1][field] = original
        self.plan.pop()
        with self.assertRaisesRegex(ValueError, "Missing axis"):
            self.report()

    def test_template_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "limits.csv"
            template(path)
            with self.assertRaises(FileExistsError):
                template(path)
            self.assertEqual(path.read_text().splitlines()[0], ",".join(HEADER))
