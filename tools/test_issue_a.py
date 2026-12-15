import unittest

from check_issue_a import check, documents


class IssueATest(unittest.TestCase):
    def test_issue_a(self):
        self.assertEqual(check(*documents()), [])

    def test_detects_changes(self):
        for index, old, new, key in [
            (0, "IN0 TB6.1 COM", "IN0 TB6.12 COM", "I00"),
            (1, "TB5.14   OUT0+", "TB5.13   OUT0+", "O00a"),
            (1, "16(+)","17(+)", "O01"),
            (1, "| P02.4 |", "| P02.3 |", "P02.4"),
            (1, "| M06 |", "| M01 |", "M01"),
            (2, "P2.14 / 15", "P2.15 / 14", "P00.1"),
            (2, "P1.11, 12", "P1.11, 13", "P05.2"),
        ]:
            with self.subTest(key=key):
                data = documents()
                self.assertIn(old, data[index])
                data[index] = data[index].replace(old, new, 1)
                self.assertIn(key, "\n".join(check(*data)))

    def test_unused_leg_conflicts_and_commons(self):
        for old, new, problem in [
            ("TB3.2/3", "TB3.2/4", "duplicate terminal A1 TB3.4"),
            ("TB4.8/9", "TB4.8/8", "missing or nonadjacent pair S01"),
            ("IN9 TB6.14 COM 15", "IN9 TB6.14 COM 12", "shared common mismatch I09"),
            ("IN16 TB5.1 COM 3", "IN16 TB5.1 COM 6", "shared common mismatch I16"),
        ]:
            with self.subTest(problem=problem):
                register, schedule, panel = documents()
                self.assertIn(old, register)
                self.assertIn(problem, "\n".join(check(register.replace(old, new, 1), schedule, panel)))

    def test_matching_panel_documents_cannot_double_book_pin(self):
        register, schedule, panel = documents()
        schedule = schedule.replace("P2.16   ENC1A", "P2.14   ENC1A", 1)
        panel = panel.replace("P2.16 / 17", "P2.14 / 17", 1)
        self.assertEqual(check(register, schedule, panel),
                         ["duplicate terminal A3 P2.14 for P00.1 and P01.1"])
