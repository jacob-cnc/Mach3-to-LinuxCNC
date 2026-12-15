import io
import unittest
from endurance_review import review


HEADER = "run,start_utc,end_utc,active_s,unexpected_motion,missed_deadlines,communication_faults,evidence\n"
START = "2026-12-15T23:59:50Z"
MID = "2026-12-16T00:00:00Z"
END = "2026-12-16T00:00:10Z"
A = f"demo,{START},{MID},8,0,0,0,log-a\n"
B = f"demo,{MID},{END},7,0,0,0,log-b\n"


def check(rows, minimum=15):
    return review(io.StringIO(HEADER + rows), "demo", START, 20, minimum)


class Endurance(unittest.TestCase):
    def test_midnight(self):
        r = check(A + B)
        self.assertEqual((r["covered_s"], r["recorded_active_s"]), (20, 15))
        self.assertEqual(r["result"], "review_required")
        self.assertEqual(r["acceptance"], "unassessed")
        self.assertEqual(check(A + B, 16)["result"], "short_duty")

    def test_missing(self):
        for rows in ("", A, B, A + B.replace(MID, MID.replace("00Z", "01Z")),
                     A + B.replace("log-b", ""), A + B.replace(",7,", ",,"),
                     A + B.replace(",0,", ",,", 1)):
            self.assertEqual(check(rows)["result"], "incomplete")

    def test_faults_survive_missing_data(self):
        r = check(A.replace("0,0,0", "2,,3"))
        self.assertEqual(r["result"], "events_recorded")
        self.assertEqual(len(r["gaps"]), 2)
        self.assertEqual([f["count"] for f in r["failures"]], [2, 3])

    def test_totals(self):
        r = check((A + B).replace("0,0,0", "1,2,3"))
        self.assertEqual(r["recorded_counts"], dict(unexpected_motion=2,
                         missed_deadlines=4, communication_faults=6))
        self.assertEqual(r["failures"][-1]["evidence"], "log-b")

    def test_reject(self):
        for rows in (A + A, B + A, A.replace(MID, START), A.replace("demo", "other"),
                     A.replace(",8,", ",11,"), A.replace(",0,", ",-1,"),
                     B.replace(END, END.replace("10Z", "11Z")), A.rstrip() + ",extra",
                     A.replace("Z", ""), A.replace(",0,", ",1.0,")):
            with self.assertRaises(ValueError):
                check(rows)
        with self.assertRaises(ValueError):
            check(A + B, 21)
