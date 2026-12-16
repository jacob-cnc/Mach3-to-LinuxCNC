"""Compare offline guided resume with the retained FreeCAD paths after arcs."""
from pathlib import Path
import sys
import unittest


class CamResume(unittest.TestCase):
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
    from machine.resume import plan_resume

    unittest.main()
