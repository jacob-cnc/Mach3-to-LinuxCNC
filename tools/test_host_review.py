from io import StringIO
from pathlib import Path
import unittest

from host_review import review

HEADER = (Path(__file__).resolve().parents[1] / "docs/hardware/host-stress.csv").read_text()
FIRST = "demo,0,10,80,0,0,0,block-A\n"
LAST = "demo,10,5,100,0,0,0,block-B\n"


def check(rows):
    return review(StringIO(HEADER + rows), deadline_ns=100, expected_cycles=15)


class HostReview(unittest.TestCase):
    def test_boundary_and_peak(self):
        result = check(FIRST + LAST)
        self.assertEqual(result["peak_evidence"], "block-B")
        self.assertEqual(result["margin_ns"], 0)
        self.assertEqual(result["findings"], [])

    def test_each_independent_failure(self):
        for pos, name in enumerate(("response exceeds deadline", "missed_deadlines",
                                    "communication_errors", "dropped_samples"), 3):
            fields = LAST.split(",")
            fields[pos] = "101" if pos == 3 else "1"
            result = check(FIRST + ",".join(fields))
            self.assertEqual(result["findings"], [dict(line=3, evidence="block-B", issues=[name])])

    def test_incomplete_or_invalid(self):
        for rows in ("", FIRST, LAST, FIRST + FIRST, FIRST + LAST + LAST,
                     FIRST + LAST.replace(",10,", ",11,"), FIRST + LAST.replace("demo", "other"),
                     FIRST + LAST.replace("100", "nan"), FIRST + LAST.replace("100", "-1"),
                     FIRST + LAST.replace("block-B", ""), FIRST + LAST.replace("100,0", "100,6")):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                check(rows)

    def test_errors_survive_later_clean_intervals(self):
        result = check("demo,0,10,104,2,3,1,block-A\n" + LAST)
        self.assertEqual(result["margin_ns"], -4)
        self.assertEqual(result["communication_errors"], 3)
        self.assertEqual(result["peak_evidence"], "block-A")
        self.assertEqual(len(result["findings"][0]["issues"]), 4)
