"""Synthetic arithmetic only. No settings for a machine."""
from io import StringIO
import unittest

import axis_review
import capacity_review as capacity
import host_review
import scale_review
from test_scale_review import DATA


def trial(step="3", pid="5/2", cps="100000", response=700000, counts=DATA, run="example"):
    axes = axis_review.evaluate(StringIO(",".join(axis_review.FIELDS) + "\n" + "".join(
        f"{axis},{i},example,200,16,1,4,mm,3000,mm/min,1,100000,200000,2500,2500,fixture\n"
        for i, axis in enumerate("XYZ"))))
    host = host_review.review(StringIO(",".join(host_review.FIELDS) + "\n" +
                              f"example,0,10,{response},0,0,0,fixture\n"),
                              deadline_ns=900000, expected_cycles=10)
    limits = StringIO(",".join(capacity.FIELDS) + "\n" + "".join(
        f"{axis},{run},{pid},{step},{cps},fixture\n" for axis in "XYZ"))
    return capacity.compare(limits, axes, scale_review.evaluate(StringIO(counts), 0),
                            host, 1000000)


class CapacityReview(unittest.TestCase):
    def test_separate_limits(self):
        report = trial()
        self.assertFalse(report["holds"])
        y = report["axes"]["Y"]
        self.assertEqual((y["feed_hz"], y["pid_hz"], y["stepgen_hz"]),
                         ("40000", "50800", "60960"))
        self.assertEqual(y["pulse_margin_hz"]["driver_hz"], "39040")
        self.assertEqual(y["signed_counts_per_inch"], -5080)
        self.assertEqual(y["counts_per_period"], "381/25")
        self.assertEqual(report["axes"]["Z"]["decoded_cps"], "60960")

    def test_holds(self):
        for args, reason in [({"pid": "1"}, "correction"), ({"pid": "4"}, "PID"),
                             ({"step": "5"}, "pulse"), ({"cps": "60960"}, "decoded"),
                             ({"response": 900000}, "Host"),
                             ({"counts": DATA.replace("0,2000,0,0,b", "0,0,0,0,b")}, "F09")]:
            with self.subTest(args=args):
                self.assertIn(reason, str(trial(**args)["holds"]))

    def test_reject_mixed_or_unbounded(self):
        for args in ({"run": "other"}, {"step": "0"}, {"pid": "0"}, {"cps": "?"}):
            with self.assertRaises(ValueError):
                trial(**args)
