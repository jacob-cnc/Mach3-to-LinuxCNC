import csv
from decimal import Decimal
import io
import unittest

from measurement_review import reduce_sheet, template, summary


def encode(rows):
    stream = io.StringIO()
    csv.writer(stream).writerows(rows)
    return stream.getvalue().encode()


class Measurements(unittest.TestCase):
    def setUp(self):
        stream = io.StringIO()
        template(stream)
        self.rows = list(csv.reader(io.StringIO(stream.getvalue())))
        for row in self.rows[1:]:
            run, state, _, station, direction, i = row[:6]
            target = Decimal({"home": "0", "near": "-2", "middle": "0", "far": "2"}[station])
            error = int(i) - 3
            error += 2 * (direction == "negative") + 3 * (state == "warm") + 4 * (run == "restart")
            factor = Decimal("25.4") if int(i) % 2 == 0 else Decimal(1)
            row[6:] = ["mm" if factor != 1 else "in", str(target * factor),
                       str((target + Decimal(error) / 1000) * factor), "fixture", "synthetic"]

    def test_known_errors(self):
        self.assertEqual(len(self.rows), 421)
        result = reduce_sheet(encode(self.rows))
        self.assertEqual(result["acceptance"], "unassessed")
        self.assertEqual(len(result["groups"]), 84)
        self.assertEqual(len(result["reversal"]), 36)
        self.assertEqual(len(result["restart"]), 42)
        self.assertEqual(len(result["thermal"]), 42)
        first = result["groups"][0]
        self.assertEqual(first["max_abs_error"]["in"], "1/500")
        self.assertEqual(first["spread"], {"in": "1/250", "mm": "127/1250"})
        self.assertEqual(first["mean_error"]["in"], "0")
        for row in result["reversal"]:
            self.assertEqual(row["signed"]["in"], "-1/500")
        for row in result["thermal"]:
            self.assertEqual(row["warm_minus_cold"]["in"], "3/1000")
        for row in result["restart"]:
            self.assertEqual(row["restart_minus_initial"]["in"], "1/250")

    def test_summary(self):
        rendered = summary(reduce_sheet(encode(self.rows)))
        self.assertIn("-0.00200000 / -0.05080000", rendered)
        self.assertIn("0.00400000 / 0.10160000", rendered)
        self.assertNotIn("fixture", rendered)
        self.assertNotIn("synthetic", rendered)
        self.assertEqual(rendered.count("## "), 4)

    def test_reordered_readings(self):
        a = reduce_sheet(encode(self.rows))
        b = reduce_sheet(encode(self.rows[:1] + self.rows[:0:-1]))
        self.assertNotEqual(a.pop("raw_sha256"), b.pop("raw_sha256"))
        self.assertEqual(a, b)

    def test_duplicate_or_missing(self):
        for rows in (self.rows[:-1], self.rows + [self.rows[1]]):
            with self.assertRaises(ValueError):
                reduce_sheet(encode(rows))

    def test_invalid_or_untraceable(self):
        for field, value in ((3, "unknown"), (5, "6"), (6, "cm"), (7, "9"),
                             (8, "inf"), (8, "0/0"), (9, ""), (10, " ")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                rows = [r.copy() for r in self.rows]
                rows[1][field] = value
                reduce_sheet(encode(rows))

    def test_collapsed_stations(self):
        for row in self.rows[1:]:
            row[7] = "0"
        with self.assertRaisesRegex(ValueError, "ordered"):
            reduce_sheet(encode(self.rows))
