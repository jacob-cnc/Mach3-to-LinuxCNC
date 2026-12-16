"""Cross-check the generated GUI ID index against the register and drawing paths."""
import csv
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware"
sys.path.insert(0, str(ROOT / "schematics"))
try:
    from legend import diagnostic_index
finally:
    sys.path.pop(0)


class DiagnosticIndex(unittest.TestCase):
    def setUp(self):
        self.register = (ROOT / "io-register.md").read_text(encoding="utf8")
        with (ROOT / "schematics/paths.csv").open(encoding="utf-8-sig", newline="") as stream:
            self.rows = list(csv.reader(stream))[1:]

    def test_lookup(self):
        index = {line.split("|")[1].strip(): line
                 for line in diagnostic_index(self.rows, self.register) if line.startswith("| ")}
        del index["ID"]
        self.assertEqual(len(index), 39)
        for sid, expected in (("I16", "E03 I16 HOLD"), ("I10", "I10a / I10b"),
                              ("I08", "reserved only"), ("I09", "E03 C09 (TB6.15)"),
                              ("P05", "P05.6 HOLD"), ("O00", "E05A O00b"),
                              ("S02", "E05A S03")):
            self.assertIn(expected, index[sid])

    def test_mapping_drift(self):
        for original, changed in (("TB6.10 COM 12", "TB6.10 COM 15"),
                                  ("IN16 TB5.1", "IN16 TB5.2"),
                                  ("TB3.2/3", "TB3.4/5"),
                                  ("TB4.8/9", "TB4.8/11"),
                                  ("TB5.13/14", "TB5.13/16"),
                                  ("TB5.21/22", "TB5.21/24"),
                                  ("| P05 | E06", "| P06 | E06")):
            with self.subTest(original=original), self.assertRaises(ValueError):
                diagnostic_index(self.rows, self.register.replace(original, changed))
