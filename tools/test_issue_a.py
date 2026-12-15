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
