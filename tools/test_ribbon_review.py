import csv
from io import StringIO
import unittest

from ribbon_review import ROOT, review, routes, template


class RibbonReview(unittest.TestCase):
    def setUp(self):
        self.legend = (ROOT / "legend.md").read_text(encoding="utf8")
        self.rows = routes(self.legend)
        self.sheet = list(csv.reader(StringIO(template(self.rows))))
        for row in self.sheet[1:]:
            row[-2:] = [row[3], "synthetic"]

    def read(self):
        stream = StringIO()
        csv.writer(stream).writerows(self.sheet)
        stream.seek(0)
        return review(stream, self.rows)

    def test_blank_and_synthetic(self):
        blank = (ROOT / "ribbons.csv").read_text(encoding="utf8")
        self.assertEqual(blank, template(self.rows))
        self.assertEqual(len(review(StringIO(blank), self.rows)), 74)
        self.assertEqual(self.read(), [])
        self.assertEqual(sum(r[-1] == "HOLD" for r in self.rows), 4)
        self.assertEqual(sum(r[-1] == "Unused" for r in self.rows), 48)

    def test_open_short_crossed_and_missing_evidence(self):
        self.sheet[3][-2] = "OPEN"
        self.sheet[47][-2] = "XT2.7 XT2.8"
        self.sheet[1][-2], self.sheet[2][-2] = "XT1.2", "XT1.1"
        self.sheet[-1][-1] = ""
        self.assertEqual(len(self.read()), 5)

    def test_missing_duplicate_and_changed_reference(self):
        last = self.sheet.pop()
        with self.assertRaises(ValueError):
            self.read()
        self.sheet.append(self.sheet[1])
        with self.assertRaises(ValueError):
            self.read()
        self.sheet[-1] = last
        self.sheet[47][7] = "Proposed"
        with self.assertRaises(ValueError):
            self.read()

    def test_crossed_design(self):
        with self.assertRaises(ValueError):
            routes(self.legend.replace("C2 → A3 P1.1 GND", "C2 → A3 P1.2 GND"))
