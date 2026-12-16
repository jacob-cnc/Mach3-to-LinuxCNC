"""Compare guided resume with retained offline FreeCAD and PureCutCNC files."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import unittest


class CamResume(unittest.TestCase):
    def test_literal_restart_values(self):
        root = Path(__file__).resolve().parents[1] / "docs/cam"
        freecad = sorted((root / "freecad/reconciled").glob("*.txt"))
        purecut = sorted((root / "purecut/controlled").glob("*.txt"))
        self.assertEqual((len(freecad), len(purecut)), (8, 4))
        manifest = root / "freecad/reconciled/SHA256SUMS"
        hashes = dict(row.split("  ")[::-1] for row in manifest.read_text().splitlines())
        report = json.loads((root / "purecut/controlled.json").read_text(encoding="utf8"))
        hashes.update({job.name: report[job.name]["sha256"] for job in purecut})
        totals = []
        for job in freecad + purecut:
            with self.subTest(job=job.name):
                self.assertEqual(hashlib.sha256(job.read_bytes()).hexdigest(), hashes[job.name])
                totals.append(self.check_literal_job(job))
        self.assertEqual(len(totals), 12)
        self.assertEqual(tuple(map(sum, zip(*totals))), (1398, 68))

    def check_literal_job(self, job):
        # Only these retained posts, with explicit absolute motion and separated
        # words. Do not derive expected positions from the planner or preview.
        source = job.read_text(encoding="utf8")
        lines = source.splitlines()
        tools = {1: ToolEntry(1, 1.0, .125), 2: ToolEntry(2, 1.5, .25)}
        state = {}
        units = tool = register = rpm = None
        accepted = refused = 0
        for line, raw in enumerate(lines, 1):
            if not raw or raw.startswith("("):
                continue
            op, *args = raw.split()
            if op in ("G20", "G21"):
                self.assertIn(op, job.name)
                units = op
            elif op == "M6":
                tool = int(args[0][1:])
                register = rpm = None
            elif op == "G43":
                register = int(args[0][1:])
                state.pop("Z", None)
            elif op == "M3":
                rpm = Decimal(args[0][1:])
            elif op == "M5":
                rpm = None
            elif op in ("G0", "G1", "G2", "G3"):
                self.assertEqual(register, tool)
                self.assertIn(tool, tools)
                if not all(key in state for key in "XYZF"):
                    with self.assertRaisesRegex(ResumeError, "not set by an absolute move|no feed rate"):
                        plan_resume(source, line, tools)
                    refused += 1
                else:
                    plan = plan_resume(source, line, tools)
                    pre = plan.preamble
                    self.assertIn(f"T{tool} M6", pre)
                    self.assertIn(f"G43 H{register}", pre)
                    self.assertIn(f"G54 G17 {units} G90", pre)
                    speeds = [Decimal(row.split()[0][1:]) for row in pre if row.endswith(" M3")]
                    self.assertEqual(speeds, [] if rpm is None else [rpm])
                    xy, = [row for row in pre if row.startswith("G0 X")]
                    approach, = [row for row in pre if row.startswith("G0 Z")]
                    zf, = [row for row in pre if row.startswith("G1 Z")]
                    self.assertLess(pre.index(xy), pre.index(approach))
                    self.assertLess(pre.index(approach), pre.index(zf))
                    clearance = Decimal("2.54" if units == "G21" else "0.1")
                    self.assertEqual(Decimal(approach[4:]), state["Z"] + clearance)
                    words = xy.split()[1:] + zf.split()[1:]
                    self.assertEqual([w[0] for w in words], list("XYZF"))
                    for word in words:
                        self.assertEqual(Decimal(word[1:]), state[word[0]], (line, word))
                    self.assertEqual(plan.body, tuple(lines[line - 1:]))
                    result = scan(plan.text, tools=set(tools), restart_preamble_lines=len(pre))
                    self.assertTrue(result.ok, (line, result.reason))
                    accepted += 1
                for word in args:
                    self.assertIn(word[0], "XYZFIJ")
                    if word[0] in "XYZF":
                        state[word[0]] = Decimal(word[1:])
            else:
                self.assertIn(raw, ("G54", "M2", "G90 G94 G17", "G90 G17 G40 G49 G80 G94",
                                    "G17 G54 G40 G49 G80 G90 G91.1 G94"))
        self.assertGreater(accepted, 0)
        self.assertGreater(refused, 0)
        print(job.name, accepted, "matched,", refused, "refused")
        return accepted, refused

    def test_after_arcs(self):
        root = Path(__file__).resolve().parents[1] / "docs/cam/freecad/reconciled"
        tools = {1: ToolEntry(1, 1.0, .125), 2: ToolEntry(2, 1.5, .25)}
        jobs = sorted(root.glob("*-v2-*.txt"))
        self.assertEqual(len(jobs), 4)
        for job in jobs:
            source = job.read_text(encoding="utf8")
            lines = source.splitlines()
            original = read_program(source)
            self.assertTrue(scan(source, tools=set(tools)).ok)
            targets = [i + 2 for i, line in enumerate(lines[:-1])
                       if line.startswith(("G2 ", "G3 "))
                       and lines[i + 1].startswith(("G1 ", "G2 ", "G3 "))]
            self.assertEqual(len(targets), 12, job.name)
            for line in targets:
                with self.subTest(job=job.name, line=line):
                    plan = plan_resume(source, line, tools)
                    n = len(plan.preamble)
                    checked = scan(plan.text, tools=set(tools), restart_preamble_lines=n)
                    self.assertTrue(checked.ok, checked.reason)
                    replay = read_program(plan.text)[n:]
                    for old, new in zip(original[line - 1:], replay, strict=True):
                        self.assertEqual(plan.source_line(new.line), old.line)
                        self.assertEqual(old.moves, new.moves, f"source line {old.line}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve(strict=True)))
    from machine.gcode_sim import read_program
    from machine.interface import ToolEntry
    from machine.program_subset import scan
    from machine.resume import ResumeError, plan_resume

    unittest.main()
