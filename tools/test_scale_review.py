from io import StringIO
import unittest

from scale_review import evaluate

DATA = """axis,phase,travel_mm,enc0_delta,enc1_delta,enc2_delta,evidence_id
X,rest,0,0,0,0,a
X,positive,10,2000,0,0,b
X,negative,-10,-2000,0,0,c
Y,rest,0,0,0,0,d
Y,positive,10,0,-2000,0,e
Y,negative,-10,0,2000,0,f
Z,rest,0,0,0,0,g
Z,positive,10,0,0,8000,h
Z,negative,-10,0,0,-8000,i
"""


class ScaleReview(unittest.TestCase):
    def test_signed_pitch(self):
        rows = evaluate(StringIO(DATA), 0)
        self.assertEqual([v["candidate_counts_per_inch"] for v in rows.values()],
                         [5080, -5080, 20320])

    def test_hold_on_bad_channel_drift_or_pitch(self):
        for bad in ["0,2000,0", "2000,1,0", "0,0,0", "-2000,0,0", "8000,0,0"]:
            with self.subTest(bad=bad):
                rows = evaluate(StringIO(DATA.replace("2000,0,0,b", bad + ",b")), 1)
                self.assertIsNone(rows["X"]["candidate_counts_per_inch"])
        rows = evaluate(StringIO(DATA.replace("0,0,0,a", "0,0,1,a")), 1)
        self.assertIn("rest drift on [2]", rows["X"]["holds"])
