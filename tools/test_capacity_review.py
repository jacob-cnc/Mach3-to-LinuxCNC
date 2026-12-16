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
    def test_candidate(self):
        ini = "[TRAJ]\nLINEAR_UNITS = inch\n[EMCMOT]\nSERVO_PERIOD = 1000000\n"
        for i, (axis, scale) in enumerate(zip("XYZ", (5080, -5080, 20320))):
            ini += f"""[AXIS_{axis}]
MIN_LIMIT=-0.75
MAX_LIMIT=0
MAX_VELOCITY=1
MAX_ACCELERATION=10
[JOINT_{i}]
HOME=0
HOME_OFFSET=0
MIN_LIMIT=-1
MAX_LIMIT=0
MAX_VELOCITY=1
MAX_ACCELERATION=12
STEPGEN_MAXACCEL=15
STEP_SCALE=-20320
ENCODER_SCALE={scale}
MAX_OUTPUT=2.50
STEPGEN_MAXVEL=3
STEPLEN=2500
STEPSPACE=2500
"""
        report = trial()
        capacity.check_ini(report, ini.encode())
        self.assertEqual(report["holds"], [])
        self.assertEqual(report["axes"]["Z"]["acceleration_ips2"]["margin"], "3")
        self.assertEqual(report["axes"]["Z"]["travel_in"]["AXIS_Z"]["unused_stroke"], "1/4")
        for offset in ("0.05", "-1.05"):
            report = trial()
            capacity.check_ini(report, ini.replace("HOME_OFFSET=0", "HOME_OFFSET=" + offset, 1).encode())
            self.assertEqual(report["axes"]["X"]["travel_in"]["homing"]["remaining_stroke"], "-1/20")
            self.assertEqual(report["holds"], ["[JOINT_0] homing span exceeds usable stroke by 1/20 in"])
        report = trial()
        report["axes"]["X"]["usable_stroke_in"] = "2"
        capacity.check_ini(report, ini.replace("HOME_OFFSET=0", "HOME_OFFSET=0.05", 1).encode())
        self.assertEqual(report["holds"], [])
        self.assertEqual(report["axes"]["X"]["travel_in"]["homing"]["span"], "21/20")
        for old, new, finding in [
            ("HOME_OFFSET=0", "HOME_OFFSET=TBD", "expected coordinate"),
            ("HOME=0", "", "expected one assignment"),
            ("MIN_LIMIT=-1", "MIN_LIMIT=-1.000001", "exceeds usable stroke"),
            ("MIN_LIMIT=-0.75", "MIN_LIMIT=0", "limits must increase"),
            ("MAX_LIMIT=0", "MAX_LIMIT=0.1", "outside joint limits"),
            ("MAX_LIMIT=0", "MAX_LIMIT=-1", "limits must increase"),
            ("MAX_LIMIT=0", "MAX_LIMIT=TBD", "expected coordinate"),
            ("MAX_LIMIT=0", "", "expected one assignment"),
            ("MAX_LIMIT=0", "MAX_LIMIT=0\nMAX_LIMIT=0", "expected one assignment"),
        ]:
            with self.subTest(limit=new):
                report = trial()
                capacity.check_ini(report, ini.replace(old, new, 1).encode())
                self.assertEqual(len(report["holds"]), 1)
                self.assertIn(finding, report["holds"][0])
        for old, new in [("MAX_ACCELERATION=10", "MAX_ACCELERATION=13"),
                         ("STEPGEN_MAXACCEL=15", "STEPGEN_MAXACCEL=12"),
                         ("STEPGEN_MAXACCEL=15", "STEPGEN_MAXACCEL=0"),
                         ("MAX_ACCELERATION=12", "MAX_ACCELERATION=TBD")]:
            with self.subTest(new=new):
                report = trial()
                capacity.check_ini(report, ini.replace(old, new, 1).encode())
                self.assertEqual(len(report["holds"]), 1)
        for old, new in [("inch", "mm"), ("-5080", "5080"), ("2.50", "TBD"),
                         ("2500", "5000"), ("1000000", "500000"),
                         ("VELOCITY=1", "VELOCITY=2"), ("-20320", "-8128"),
                         ("MAXVEL=3", "MAXVEL=3\nSTEPGEN_MAXVEL=3"), ("STEPLEN=2500", "")]:
            with self.subTest(new=new):
                report = trial()
                capacity.check_ini(report, ini.replace(old, new, 1).encode())
                self.assertEqual(len(report["holds"]), 1)
        with self.assertRaises(ValueError):
            capacity.check_ini(trial(), b"#INCLUDE other.ini")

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
