import io
from pathlib import Path
import unittest

from axis_review import calculate, evaluate, FIELDS


def sample(**changes):
    data = dict(zip(FIELDS, "X 0 example 200 16 1 4 mm 3000 mm/min 1 100000 200000 2500 2500 fixture".split()))
    return calculate(dict(data, **changes))


class AxisReview(unittest.TestCase):
    def test_plan_example(self):
        result = sample()
        self.assertEqual(result["pulses_per_inch"], "20320")
        self.assertEqual(result["required_hz"], "40000")
        self.assertEqual(result["headroom_hz"]["timing_hz"], "160000")
        self.assertEqual(result["comparison"], "below stated limits")

    def test_independent_units_and_ratio(self):
        self.assertEqual(sample(lead="20/127", lead_unit="in"), sample())
        self.assertEqual(sample(max_feed="15000/127", feed_unit="in/min"), sample())
        self.assertEqual(sample(motor_rev_per_screw_rev="3/2")["required_hz"], "60000")

    def test_no_margin_or_excess(self):
        for changes in (dict(driver_hz="40000"), dict(board_hz="39999"),
                        dict(steplen_ns="22500"), dict(driver_hz="", board_hz="20000")):
            self.assertEqual(sample(**changes)["comparison"], "at or above limit")

    def test_missing_data(self):
        for key in FIELDS[2:]:
            self.assertEqual(sample(**{key: ""})["comparison"], "incomplete", key)

    def test_invalid_numbers_and_units(self):
        for key, value in (("full_steps_rev", "1.5"), ("microsteps", "0"),
                           ("max_feed", "NaN"), ("driver_hz", "inf"), ("lead", "-1"),
                           ("lead_unit", "mm/min"), ("feed_unit", "in/s"),
                           ("motor_rev_per_screw_rev", "1/0")):
            with self.assertRaises(ValueError):
                sample(**{key: value})

    def test_sheet(self):
        header = ",".join(FIELDS)
        rows = [f"{axis},{i}" + "," * (len(FIELDS)-2) for i, axis in enumerate("XYZ")]
        self.assertEqual(len(evaluate(io.StringIO("\n".join([header] + rows)))), 3)
        for bad in (rows[:2], rows[::-1], rows + rows, [rows[0]+","] + rows[1:]):
            with self.assertRaises(ValueError):
                evaluate(io.StringIO("\n".join([header] + bad)))

    def test_register_order(self):
        sheet = Path(__file__).resolve().parents[1] / "docs/hardware/axes.csv"
        with sheet.open(encoding="utf8") as stream:
            self.assertEqual([r["axis"] for r in evaluate(stream)], list("XYZ"))
