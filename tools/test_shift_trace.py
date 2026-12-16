"""Path comparisons independent of the GUI checkout."""
import unittest

from check_mock_shift import check_path


class Trace(unittest.TestCase):
    def test_two_legs(self):
        check_path([("running", .1, 0, 0), ("running", .25, .1, 0),
                    ("idle", .25, .5, 0)])

    def test_matching_endpoint_is_insufficient(self):
        start = ("running", .1, 0, 0)
        second = ("running", .25, .1, 0)
        end = ("idle", .25, .5, 0)
        for trace in (
            [start, ("running", .2, .05, 0), second, end],
            [start, ("running", .05, 0, 0), second, end],
            [start, ("running", .2, 0, .01), second, end],
            [start, ("running", float("nan"), 0, 0), second, end],
            [second, end], [start, end], [start, second], [],
        ):
            with self.subTest(trace=trace), self.assertRaises(ValueError):
                check_path(trace)
