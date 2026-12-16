"""Synthetic reports exercise bookkeeping only. No interpreter results."""
import unittest

from check_cam_report import compare, inputs, verify


class Report(unittest.TestCase):
    def setUp(self):
        self.rows = [
            f"## {name}: PASS\n- input SHA-256: {digest}\n"
            "- interpreter: 10 moves | machine X 1.0000..4.0000 Y 1.0000..5.0000 Z -2.0000..0.0000\n"
            "- travel and arc bounds: inside travel\n- subset: Inside the accepted SIM subset"
            for name, digest in sorted(inputs())
        ]

    def test_complete_any_order(self):
        self.assertEqual(len(self.rows), 28)
        verify("\n\n".join(reversed(self.rows)) + "\n\n")

    def test_baseline_requires_both_complete_reports(self):
        report = "\n\n".join(self.rows)
        compare(report, "\n\n".join(reversed(self.rows)))
        incomplete = "\n\n".join(self.rows[:-1])
        for pair in ((report, incomplete), (incomplete, report)):
            with self.assertRaisesRegex(ValueError, "missing"):
                compare(*pair)

    def test_consistent_drift_across_all_copies(self):
        baseline = "\n\n".join(self.rows)
        for old, new in (("10 moves", "11 moves"), ("4.0000", "4.0001")):
            changed = baseline.replace(old, new)
            verify(changed)
            with self.assertRaisesRegex(ValueError, "motion differs"):
                compare(changed, baseline)

    def test_incomplete_or_extra(self):
        for rows in ([], self.rows[1:], self.rows + self.rows[:1],
                     [self.rows[1]] + self.rows[1:]):
            with self.assertRaises(ValueError):
                verify("\n\n".join(rows))

    def test_one_changed_row(self):
        for old, new in (("PASS", "BLOCK"), ("10 moves", "11 moves"),
                         ("4.0000", "4.0001"), ("4.0000", "-1.0000"),
                         ("inside travel", "unverified"), ("Inside", "Outside"),
                         ("SHA-256: ", "SHA-256: f"), ("plate-inch", "plate-mm")):
            with self.subTest(change=new), self.assertRaises(ValueError):
                first = self.rows[0].replace(old, new)
                verify("\n\n".join([first] + self.rows[1:]))
