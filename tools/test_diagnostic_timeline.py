import unittest

from diagnostic_timeline import timeline


class TimelineTest(unittest.TestCase):
    def setUp(self):
        row = dict(request="-", command="controller", result="message",
                   detail="fixture", local_time="23:59:59")
        self.data = dict(display_session="test", exported="fixture", mode_at_export="offline",
                         rows=[row], missing_rows=0, discarded_status_changes=0,
                         status_changes=[dict(after_rows=0, connected=True),
                                         dict(after_rows=0, connected=False)])

    def test_same_position_and_trailing_message(self):
        result = timeline(self.data)
        self.assertEqual([e["kind"] for e in result["events"]], ["status", "status", "row"])
        self.assertFalse(result["events"][1]["record"]["connected"])
        self.assertEqual(result["events"][2]["record"]["request"], "-")
        self.assertFalse(result["warnings"])

    def test_gaps(self):
        self.data.update(missing_rows=2, discarded_status_changes=1)
        self.assertEqual(len(timeline(self.data)["warnings"]), 2)

    def test_invalid_order_or_offset(self):
        self.data["status_changes"][0]["after_rows"] = 1
        for offset in (0, 2, True, -1):
            self.data["status_changes"][1]["after_rows"] = offset
            with self.assertRaises(ValueError):
                timeline(self.data)
