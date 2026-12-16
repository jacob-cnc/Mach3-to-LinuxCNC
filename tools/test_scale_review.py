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
    def test_raw_readings(self):
        raw = DATA.replace("enc0_delta,enc1_delta,enc2_delta",
                           "enc0_start,enc1_start,enc2_start,enc0_end,enc1_end,enc2_end")
        lines = raw.splitlines()
        for i in range(1, len(lines)):
            fields = lines[i].split(",")
            start = [-101, 222, 17]
            end = [a + int(b) for a, b in zip(start, fields[3:6])]
            fields[3:6] = map(str, start + end)
            lines[i] = ",".join(fields)
        sheet = "\n".join(lines)
        self.assertEqual(evaluate(StringIO(sheet), 0), evaluate(StringIO(DATA), 0))
        with self.assertRaisesRegex(ValueError, "wrap"):
            evaluate(StringIO(sheet.replace("-101", "-2147483648", 1).replace(
                "17,-101,", "17,42,", 1)), 0)

    def test_signed_pitch(self):
        rows = evaluate(StringIO(DATA), 0)
        self.assertEqual([v["candidate_counts_per_inch"] for v in rows.values()],
                         [5080, -5080, 20320])

    def test_swapped_channel_is_visible_but_never_remapped(self):
        swapped = DATA.replace("2000,0,0,b", "0,2000,0,b").replace("-2000,0,0,c", "0,-2000,0,c")
        x = evaluate(StringIO(swapped), 1)["X"]
        self.assertEqual(x["channel"], 0)
        self.assertFalse(x["log_endpoints_matched"])
        self.assertIsNone(x["candidate_counts_per_inch"])
        for phase in ("positive", "negative"):
            self.assertEqual(x["observations"][phase]["active_channels"], [1])

    def test_hold_on_bad_channel_drift_or_pitch(self):
        for bad in ["0,2000,0", "2000,1,0", "0,0,0", "-2000,0,0", "8000,0,0"]:
            with self.subTest(bad=bad):
                rows = evaluate(StringIO(DATA.replace("2000,0,0,b", bad + ",b")), 1)
                self.assertIsNone(rows["X"]["candidate_counts_per_inch"])
        rows = evaluate(StringIO(DATA.replace("0,0,0,a", "0,0,1,a")), 1)
        self.assertIn("rest drift on [2]", rows["X"]["holds"])
