from io import StringIO
import unittest

from exception_review import ROOT, review


class Exceptions(unittest.TestCase):
    def setUp(self):
        self.ledger = (ROOT / "exceptions.csv").read_text(encoding="utf8")
        self.legend = (ROOT / "schematics/legend.md").read_text(encoding="utf8")

    def test_ledger(self):
        result = review(StringIO(self.ledger), self.legend)
        self.assertEqual(result["legend_tags"], 46)
        self.assertEqual(len(result["unpriced"]), 31)
        self.assertEqual(result["quoted_subtotal_cents"], 14651)
        for tag in ("C2", "C3"):
            self.assertEqual(result["quoted"][tag]["surplus"], 1)

    def test_partial_pack(self):
        ledger = self.ledger.replace("1,2,9.79", "3,2,9.79")
        self.assertEqual(review(StringIO(ledger), self.legend)["quoted"]["C2"],
                         dict(packs=2, surplus=1, cents=1958))

    def test_invalid(self):
        for a, b in (("XT1,", "XP1,"), ("XT1,", "XT2,"), ("1,2,9.79", "1,,9.79"),
                     ("7.99", "7.999"), ("1,2,8.49", "0,2,8.49")):
            with self.subTest(b=b), self.assertRaises(ValueError):
                review(StringIO(self.ledger.replace(a, b)), self.legend)
