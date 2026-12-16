"""Synthetic geometry, no device access."""
from io import StringIO
import unittest

from scale_fit import FIELDS, review

INI = "[TRAJ]\nLINEAR_UNITS=inch\n" + "".join(
    f"""[AXIS_{axis}]
MIN_LIMIT=-1
MAX_LIMIT=0
[JOINT_{i}]
MIN_LIMIT=-1
MAX_LIMIT=0
HOME=0
HOME_OFFSET=0.05
""" for i, axis in enumerate("XYZ"))
CSV = ",".join(FIELDS) + "\n" + "".join(
    f"{axis},unit{i},-27,3,1,1,sample\n" for i, axis in enumerate("XYZ"))


class ScaleFit(unittest.TestCase):
    def test_endpoints(self):
        report = review(INI.encode(), StringIO(CSV))
        self.assertEqual(report["holds"], [])
        z = report["axes"]["Z"]
        self.assertEqual(z["minimum_span_mm"], "26.67")
        self.assertEqual(z["low_remaining_mm"], "0.6")
        self.assertEqual(z["high_remaining_mm"], "0.73")

    def test_equal_length_shift(self):
        for window, side in (("-26,4", "low"), ("-28,2", "high")):
            report = review(INI.encode(), StringIO(CSV.replace("-27,3", window, 1)))
            self.assertEqual(report["holds"], [f"X no positive {side} margin after allowance"])

    def test_missing_or_reused_scale(self):
        for serial, reason in (("", "incomplete"), ("UNIT0", "duplicate")):
            report = review(INI.encode(), StringIO(CSV.replace("unit1", serial)))
            self.assertIn("Y " + reason, report["holds"][0])

    def test_no_margin(self):
        report = review(INI.encode(), StringIO(CSV.replace("-27,3", "-26.4,3", 1)))
        self.assertEqual(report["holds"], ["X no positive low margin after allowance"])
