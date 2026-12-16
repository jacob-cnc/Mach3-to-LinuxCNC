"""Native QET save comparison regression checks using disposable XML."""
from collections import Counter
from pathlib import Path
import runpy
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware/schematics/qet"
compare = runpy.run_path(str(ROOT / "roundtrip.py"))["compare"]
MASTER = ROOT / "3040.qet"


class NativeCopy(unittest.TestCase):
    def test_reformat_and_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "saved.qet"
            tree = ET.parse(MASTER)
            label = tree.find("diagram/inputs/input")
            label.set("text", "<html><head><style>test</style></head><body>" +
                      label.get("text") + "</body></html>")
            tree.write(copy)
            self.assertEqual(compare(MASTER, copy), Counter(folio=16, element=303, wire=109, label=234))
            for path, key in (("diagram", "title"), ("diagram/inputs/input", "text"),
                              ("diagram/elements/element", "x"),
                              ("diagram/conductors/conductor", "terminal2"),
                              ("diagram/conductors/conductor", "num")):
                node = tree.find(path)
                old = node.attrib[key]
                node.set(key, "changed")
                tree.write(copy)
                with self.subTest(path=path, key=key), self.assertRaises(ValueError):
                    compare(MASTER, copy)
                node.set(key, old)

    def test_master_is_not_a_copy(self):
        with self.assertRaisesRegex(ValueError, "separate"):
            compare(MASTER, MASTER)
