"""Compare full and guided runs in a trusted offline GUI review tree."""
import os
from pathlib import Path
import sys
import tempfile
import unittest


class PromptReview(unittest.TestCase):
    def exercise(self, path, expected):
        clock = FakeClock()
        b = MockBackend(clock=clock)
        win = MainWindow(b, start_timer=False)
        run = win.run
        target = path.read_text().splitlines().index("G1 Y1.0") + 1

        def inspect(prompts):
            snap = b.snapshot
            self.assertEqual((snap.mist_requested, snap.flood_requested), prompts)
            label = run.lbl_coolant.text()
            self.assertIn("manual", label.lower())
            self.assertEqual(("M7" in label, "M8" in label), prompts)
            for sid in ("O04", "O05", "I15"):
                self.assertIsNone(snap.diagnostics[sid].commanded)

        def execute():
            press_start(win, clock)
            seen = False
            for _ in range(600):
                clock.advance(.1)
                win.tick()
                if b.snapshot.program_state is ProgramState.IDLE:
                    break
                if run._line == target:
                    inspect(expected)
                    seen = True
            self.assertTrue(seen, b.log)
            self.assertIs(b.snapshot.program_state, ProgramState.IDLE)
            no_faults(b)
            inspect((False, False))
            return tuple(a.machine_in for a in b.snapshot.axes)

        try:
            ready_with_program(win, clock, str(path))
            end = execute()
            # Leave opposite prompts active to expose residual state.
            for code, active in zip(("M7", "M8"), expected):
                if not active:
                    self.assertTrue(b.mdi(code).ok)
                    step(win, clock, .1)
            previous = tuple(not flag for flag in expected)
            inspect(previous)
            run.spin_line.setValue(target)
            run.confirm = lambda plan: True
            plan = run.request_resume()
            self.assertIsNotNone(plan)
            step(win, clock, .1)
            inspect(previous)
            self.assertEqual(win.gate.loaded.restart_preamble_lines, len(plan.preamble))
            self.assertEqual(execute(), end)
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

    def test_manual_prompts(self):
        for codes, expected in (("M7\nM8", (True, True)), ("M8\nM7", (True, True)),
                                ("M8\nM9\nM7", (True, False)), ("M7\nM9\nM8", (False, True)),
                                ("M7\nM8\nM9", (False, False))):
            with self.subTest(codes=codes), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "manual.ngc"
                path.write_bytes(PROGRAM.replace("G0 Z0.25", codes + "\nG0 Z0.25", 1).encode())
                self.exercise(path, expected)


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve(strict=True)))
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.cycle import ProgramState
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock
    from tests.gui.test_run_resume import PROGRAM, no_faults, press_start, ready_with_program, step

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        unittest.main()
