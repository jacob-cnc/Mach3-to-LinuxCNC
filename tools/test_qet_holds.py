"""Review G. Mutate in-memory copies only. Never save a changed drawing."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET


QET = Path(__file__).resolve().parents[1] / "docs/hardware/schematics/qet"


class HeldEndpoints(unittest.TestCase):
    def test_master(self):
        runpy.run_path(str(QET / "check.py"))

    def test_swapped_open_endpoints(self):
        parse = ET.parse
        for first, second in (("ST1", "ST2"), ("O01", "O02"), ("R03", "R04"),
                              ("SB1L", "SB2L"), ("I12", "I13"), ("C1.7", "C1.8"), ("P00.3", "P01.3"),
                              ("P05.5", "P05.6")):
            with self.subTest(path=first):
                tree = parse(QET / "3040.qet")

                def endpoint(key):
                    page, note = next((p, n) for p in tree.findall("diagram")
                                      for n in p.findall("inputs/input")
                                      if key + "    HOLD" in n.get("text"))
                    y = int(note.get("y")) + 15
                    # R03 and R04 have identical open destinations. Swap their sources.
                    choose = min if first == "R03" else max
                    return choose((e for e in page.findall("elements/element") if int(e.get("y")) == y),
                                  key=lambda e: int(e.get("x")))

                left, right = endpoint(first), endpoint(second)
                a, b = left.get("type"), right.get("type")
                self.assertNotEqual(a, b)
                left.set("type", b)
                right.set("type", a)

                def load(path):
                    return tree if path == QET / "3040.qet" else parse(path)

                with patch.object(ET, "parse", load), self.assertRaisesRegex(AssertionError, first):
                    runpy.run_path(str(QET / "check.py"))
