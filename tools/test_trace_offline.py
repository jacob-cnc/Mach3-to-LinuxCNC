import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from trace_offline import run


class OfflineTrace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.gui = root / "gui"
        self.out = root / "trace"
        for name in ("logic", "backend", "gui", "sim"):
            (self.gui / "tests" / name).mkdir(parents=True)
        (self.gui / "tests/sim/test_excluded.py").write_text("raise AssertionError()")

    def test_reject_in_tree_or_existing(self):
        with self.assertRaises(ValueError):
            run(self.gui, self.gui / "logs")
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            run(self.gui, self.out)

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "offline pytest environment")
    def test_abrupt_child(self):
        (self.gui / "tests/gui/test_sample.py").write_text(
            "import os\ndef test_sample():\n    os._exit(73)\n")
        self.assertEqual(run(self.gui, self.out), 73)
        rows = (self.out / "phases.jsonl").read_text().splitlines()
        last = json.loads(rows[-1])
        self.assertEqual(last["phase"], "call")
        self.assertEqual(last["node"], "tests/gui/test_sample.py::test_sample")
        self.assertEqual(json.loads((self.out / "exit.json").read_text())["returncode"], 73)
