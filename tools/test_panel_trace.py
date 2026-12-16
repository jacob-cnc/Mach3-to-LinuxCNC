from pathlib import Path
from io import StringIO
import unittest

from review_panel_trace import review

TRACE = (Path(__file__).resolve().parents[1] / "docs/hardware/panel-synthetic.csv").read_text()


class PanelTrace(unittest.TestCase):
    def test_rebase_and_wrap(self):
        report = review(StringIO(TRACE), 4)
        self.assertEqual(report["holds"], [])
        self.assertEqual((report["wraps"], report["recoveries"]), (2, 1))

    def test_lost_reserved_recovered_and_ambiguous(self):
        for old, new in [("3,0,,,,,0", "3,0,,,,,1"), ("99,25,0", "99,25,1"),
                         ("100,25,0", "100,25,4"), ("35,100,24", "163,100,24")]:
            with self.subTest(old=old):
                self.assertTrue(review(StringIO(TRACE.replace(old, new)), 4)["holds"])

    def test_gap_and_unbounded_rate(self):
        with self.assertRaisesRegex(ValueError, "tick"):
            review(StringIO(TRACE.replace("6,1,2,35", "7,1,2,35")), 4)
        with self.assertRaisesRegex(ValueError, "127"):
            review(StringIO(TRACE), 128)

    def test_buffered_transfer(self):
        data = (Path(__file__).resolve().parents[1] / "docs/hardware/panel-buffer-synthetic.csv").read_text()
        report = review(StringIO(data), 4)
        self.assertEqual(report["holds"], [])
        self.assertEqual(report["post_write_fault_ticks"], 1)
        for old, new, reason in [
            ("3,0,2,0,255", "3,0,2,1,255", "buffered XYZ"),
            ("1,9,120", "1,0,120", "validity differs"),
            ("0,35,100,25", "0,35,101,25", "buffered XYZ"),
            ("1,9,120", "1,9,121", None),
        ]:
            with self.subTest(new=new):
                holds = review(StringIO(data.replace(old, new, 1)), 4)["holds"]
                if reason:
                    self.assertTrue(any(reason in h for h in holds), holds)
                else:
                    self.assertEqual(holds, [])
