import importlib.util
import json
import subprocess
from pathlib import Path
import tempfile
import unittest

from trace_offline import run
from check_offline_trace import check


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

    def test_filtered_collection_refused(self):
        with self.assertRaisesRegex(ValueError, "full offline"):
            run(self.gui, self.out, "test_one", independent=True)
        self.assertFalse(self.out.exists())

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "offline pytest environment")
    def test_independent_order_and_single_execution(self):
        (self.gui / "tests/gui/test_sample.py").write_text(
            "from pathlib import Path\n"
            "def test_first(): Path('once').touch(exist_ok=False)\n"
            "def test_second(): assert Path('once').exists()\n")
        self.assertEqual(run(self.gui, self.out, independent=True), 0)
        self.assertIn("both ordered", check(self.out, 2))
        reference = self.out / "independent.json"
        ids = json.loads(reference.read_text())
        for wrong in (ids[::-1], [ids[0], ids[0]], [ids[0], "replacement"], ids[:1]):
            reference.write_text(json.dumps(wrong))
            with self.assertRaisesRegex(ValueError, "independent collection"):
                check(self.out, 2)
        reference.unlink()
        with self.assertRaises(FileNotFoundError):
            check(self.out, 2)
        (self.out / "exit.json").write_text('{"expression":"","returncode":0}')
        with self.assertRaises(FileNotFoundError):
            check(self.out, 2, independent=True)

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "offline pytest environment")
    def test_collection_failure_never_dispatches_execution(self):
        (self.gui / "tests/gui/test_sample.py").write_text("raise RuntimeError('fixture')\n")
        with self.assertRaises(subprocess.CalledProcessError):
            run(self.gui, self.out, independent=True)
        self.assertTrue((self.out / "collection.log").exists())
        for name in ("pytest.log", "phases.jsonl", "exit.json", "independent.json"):
            self.assertFalse((self.out / name).exists())

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "offline pytest environment")
    def test_journal_integrity(self):
        (self.gui / "tests/gui/test_sample.py").write_text(
            "def test_one(): pass\ndef test_two(): pass\n")
        self.assertEqual(run(self.gui, self.out), 0)
        self.assertEqual(check(self.out, 2), "collection matched")
        with self.assertRaisesRegex(ValueError, "Expected 3"):
            check(self.out, 3)
        path = self.out / "phases.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        def write(items):
            path.write_text("".join(json.dumps(row) + "\n" for row in items))
        write(rows[:1] + rows[2:])
        self.assertIn("legacy", check(self.out, 2))
        for bad in (rows[:-1], rows[:-2] + rows[-1:], rows + rows[-1:],
                    rows[:2] + rows[2:8] * 2 + rows[-1:],
                    rows[:1] + [dict(rows[1], nodes=[])] + rows[2:],
                    rows[:5] + [dict(rows[5], outcome="skipped")] + rows[6:]):
            write(bad)
            with self.assertRaises(ValueError):
                check(self.out, 2)
        write(rows)
        for code, expression in ((0, "test_one"), (73, "")):
            (self.out / "exit.json").write_text(json.dumps(
                dict(returncode=code, expression=expression)))
            with self.assertRaises(ValueError):
                check(self.out, 2)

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
