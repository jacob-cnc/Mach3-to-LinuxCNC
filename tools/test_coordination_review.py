import unittest

from coordination_review import review


HEADER = b"ns,cmd_x,cmd_y,cmd_z,fb_x,fb_y,fb_z\n"
DATA = HEADER + b"0,0,0,0,0,0,0\n10,.5,.25,0,.51,.23,.01\n20,1,.5,0,1,.5,0\n"
PLAN = dict(unit="in", source="synthetic", start=["0"]*3,
            target=["1", ".5", "0"], max_gap_ns=10)


class Coordination(unittest.TestCase):
    def test_peaks_and_endpoint(self):
        report = review(DATA, **PLAN, measured=[".999", ".5", "0"], instrument="fixture")
        self.assertEqual(report["segment"], "XY")
        self.assertEqual(report["independent_end_error"]["X"]["in"], "-1/1000")
        self.assertEqual(report["feedback_end_error"]["X"]["in"], "0")
        peaks = report["peak_command_minus_feedback"]
        self.assertEqual(peaks["X"]["signed"]["in"], "-1/100")
        self.assertEqual(peaks["Y"]["absolute"]["mm"], "127/250")
        self.assertEqual(peaks["Z"]["ns"], 10)
        self.assertEqual(report["acceptance"], "unassessed")

    def test_metric_loopback_wrong_endpoint(self):
        data = HEADER + b"0,0,0,0,0,0,0\n10,10,5,-1,10,5,-1\n21,25.4,10,-2,25.4,10,-2\n"
        plan = dict(PLAN, unit="mm", target=["50.8", "10", "-2"], source="sim-loopback")
        r = review(data, **plan)
        self.assertEqual(r["segment"], "XYZ")
        self.assertEqual(r["command_end_error"]["X"]["in"], "-1")
        self.assertEqual(r["peak_command_minus_feedback"]["X"]["absolute"]["in"], "0")
        self.assertIsNone(r["independent_end_error"])
        self.assertEqual((r["gaps"], r["largest_gap_ns"]), (1, 11))

    def test_missing_and_malformed(self):
        for data in (HEADER, DATA.replace(b".23", b""), DATA.replace(b".23", b"nan"),
                     DATA.replace(b"20,", b"10,"), DATA.replace(b"20,", b"9,"),
                     DATA.replace(b"cmd_x", b"X"), DATA.split(b"20,")[0]):
            with self.assertRaises(ValueError):
                review(data, **PLAN)

    def test_bad_provenance(self):
        for change in (dict(source="sim-loopback"), dict(source="unknown"),
                       dict(measured=["1", ".5", "0"]), dict(instrument="fixture"),
                       dict(max_gap_ns=0), dict(target=["1", "0", "0"])):
            with self.assertRaises(ValueError):
                review(DATA, **(PLAN | change))
