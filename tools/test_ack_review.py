import unittest

from ack_review import review


def trace():
    def row(ns, event, **fields):
        return dict(ns=ns, event=event, test="demo", thread=1, connection=1,
                    serial=None, cached={}, waiting=0, **fields)

    def call(ns, event, method, **fields):
        return row(ns, event, method=method, caller="demo", **fields)

    return [row(0, "connected"), call(1, "begin", "mode", mode=1),
            call(2, "end", "mode"), call(3, "begin", "mode", mode=3),
            call(4, "end", "mode"), call(5, "begin", "wait_complete"),
            call(17, "end", "wait_complete", result=-1),
            row(18, "poll_after_timeout", connected=True, freshness="fresh")]


class Acknowledgments(unittest.TestCase):
    def test_order_without_overlap(self):
        rows = trace()
        r = review(rows, rows[:])
        self.assertEqual(r["mode_during_wait_lines"], [])
        self.assertEqual(r["first_timeout"]["elapsed_ns"], 12)
        self.assertEqual([m["mode"] for m in r["first_timeout"]["recent_modes"]], [1, 3])
        self.assertEqual(r["next_poll"]["line"], 8)

    def test_interleaved_thread(self):
        rows = trace()
        rows[6:6] = [dict(rows[i], thread=2, ns=i+6, waiting=1) for i in (1, 2)]
        self.assertEqual(review(rows)["mode_during_wait_lines"], [7])
        self.assertEqual(review(rows)["first_timeout"]["thread"], 1)

    def test_truncation_and_reconnect(self):
        rows = trace()
        self.assertEqual(review(rows[:6])["unfinished"][0]["line"], 6)
        other = [dict(r, connection=2, ns=r["ns"]+20) for r in rows]
        full = rows[:-1] + other
        r = review(full, full[:])
        self.assertIsNone(r["next_poll"])
        self.assertEqual(r["timeouts"], 2)
        self.assertEqual(r["unpolled_timeout_end_lines"], [7])
        self.assertEqual(r["timeout_polls"][0]["connection"], 2)
        self.assertEqual(r["timeout_polls"][0]["timeout_end_lines"], [14])

    def test_coalesced_and_later_polls(self):
        rows = trace()
        full = rows[:7] + rows[5:] + rows[5:]
        result = review(full, full[:10])
        self.assertEqual(result["next_poll"]["timeout_end_lines"], [7, 9])
        self.assertEqual(result["timeout_polls"][1]["timeout_end_lines"], [12])
        self.assertEqual(result["unpolled_timeout_end_lines"], [])
        with self.assertRaises(ValueError):
            review(full, full)

    def test_poll_logged_before_wait_end(self):
        rows = trace()
        full = rows[:6] + [dict(rows[-1], thread=2, ns=16), rows[6]]
        r = review(full, full[:-1])
        self.assertEqual(r["timeout_polls"][0]["timeout_end_lines"], [])
        self.assertIsNone(r["next_poll"])
        self.assertEqual(r["unpolled_timeout_end_lines"], [8])

    def test_error(self):
        rows = trace()[:7]
        rows[-1].update(event="error", exception="ValueError")
        r = review(rows)
        self.assertEqual(len(r["errors"]), 1)
        self.assertIsNone(r["first_timeout"])

    def test_bad_input(self):
        rows = trace()
        for bad in ([], rows[1:], rows[:1]+rows[2:], rows+rows, rows[:2]+rows[6:]):
            with self.assertRaises(ValueError):
                review(bad)
        with self.assertRaises(ValueError):
            review(rows, [dict(r, test="other") for r in rows])
