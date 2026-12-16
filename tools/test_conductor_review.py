import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from conductor_review import ROOT, FIXED, audit, schedule, template


class Conductors(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "survey.csv"
        self.rows = schedule()
        template(self.path, self.rows)
        with self.path.open(newline="", encoding="utf8") as stream:
            self.header, *self.data = csv.reader(stream)

    def check(self):
        with self.path.open("w", newline="", encoding="utf8") as stream:
            writer = csv.writer(stream)
            writer.writerows([self.header, *self.data])
        return audit(self.path, self.rows)

    def test_review_g(self):
        self.assertEqual(self.path.read_bytes(), (ROOT / "conductors.csv").read_bytes())
        self.assertEqual(audit(self.path, self.rows)["?"], 109)
        self.assertNotIn("AC6", self.rows)
        self.assertNotIn("P05.5", self.rows)
        self.assertIn("F1 inline fuse", self.rows["L01a"][-1])
        self.assertIn("X minimum NC", self.rows["I00b"][4])
        with self.assertRaises(FileExistsError):
            template(self.path, self.rows)

    def test_reordered_and_incomplete(self):
        self.data.reverse()
        self.assertEqual(self.check()["?"], 109)
        row = self.data.pop()
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.check()
        self.data.append(self.data[0])
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.check()
        self.data[-1] = row
        for column in range(len(FIXED)):
            row[column] += "x"
            with self.assertRaisesRegex(ValueError, "changed"):
                self.check()
            row[column] = row[column][:-1]

    def test_observations(self):
        self.data[0][-3] = "match"
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.check()
        self.data[0][-3] = "difference"
        with self.assertRaisesRegex(ValueError, "Document"):
            self.check()
        self.data[0][-2:] = ["photo1", "unidentified end"]
        self.assertEqual(self.check()["difference"], 1)
        for i, row in enumerate(self.data):
            row[len(FIXED):] = ["Cable", str(i), "A", "B", "none", "match", "test", "?"]
        self.assertEqual(self.check()["match"], 109)
        self.data[-1][len(FIXED):len(FIXED)+2] = [" cable ", "0"]
        with self.assertRaisesRegex(ValueError, "Same cable core"):
            self.check()
