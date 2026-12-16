"""Compare full and guided runs in a trusted offline GUI review tree."""
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest


class PromptReview(unittest.TestCase):
    def test_cycle_recovery(self):
        for fault in ("disconnect", "stale"):
            for state in (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT):
                with self.subTest(fault=fault, state=state), tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "part.ngc"
                    path.write_text(PROGRAM)
                    self.check_cycle(path, fault, state)

    def check_cycle(self, path, fault, state):
        clock = FakeClock()
        b = MockBackend(clock=clock)
        win = MainWindow(b, start_timer=False)

        def until(condition):
            for _ in range(240):
                clock.advance(.1)
                win.tick()
                if condition():
                    return
            self.fail((b.snapshot.program_state, b.snapshot.program_line, b.log[-4:]))

        def position():
            return tuple(a.machine_in for a in b.snapshot.axes)

        try:
            ready_with_program(win, clock, str(path))
            press_start(win, clock)
            until(lambda: b.snapshot.program_line == 10)
            step(win, clock, .3)
            if state is ProgramState.PAUSED:
                b.panel_buttons(pause=True)
                step(win, clock, .1)
                b.panel_buttons(pause=False)
                step(win, clock, .4)
            elif state is ProgramState.STEP_WAIT:
                win.run.btn_single.click()
                until(lambda: b.snapshot.program_state is state)
            self.assertIs(b.snapshot.program_state, state)
            start = position()
            if fault == "disconnect":
                b.disconnect()
            else:
                b.inject_stale(True)
            b.panel_buttons(start=True)
            step(win, clock, .2)
            if fault == "disconnect":
                b.reconnect()
            else:
                b.inject_stale(False)
            step(win, clock, .3)
            b.panel_buttons(start=False)
            step(win, clock, .2)
            self.assertIs(b.snapshot.program_state, state)
            self.assertEqual(b.snapshot.program_line, 10)
            if state is ProgramState.RUNNING:
                self.assertGreater(position()[0], start[0])
            else:
                self.assertEqual(position(), start)
                press_start(win, clock)
                self.assertIs(b.snapshot.program_state, ProgramState.RUNNING)
                if state is ProgramState.STEP_WAIT:
                    until(lambda: b.snapshot.program_state is state)
                    self.assertEqual(b.snapshot.program_line, 11)
                    self.assertAlmostEqual(position()[1] - start[1], 1.0)
                    win.run.btn_single.click()
                    step(win, clock, .1)
                    self.assertIs(b.snapshot.program_state, ProgramState.PAUSED)
                    self.assertFalse(b.snapshot.single_block)
                    press_start(win, clock)
            run_to_end(win, clock)
            no_faults(b)
            for axis, expected in zip(b.snapshot.axes, (.25, 1., .25), strict=True):
                self.assertAlmostEqual(axis.work_in, expected)
            self.assertEqual(sum(r.command == "run_program" for _, r, _ in b.command_log), 1)
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

    def test_interrupted_start(self):
        for fault in ("disconnect", "stale"):
            for timing in ("before", "during", "between_ticks"):
                with self.subTest(fault=fault, timing=timing), tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "part.ngc"
                    path.write_text(PROGRAM)
                    self.check_interruption(path, fault, timing)

    def check_interruption(self, path, fault, timing):
        clock = FakeClock()
        b = MockBackend(clock=clock)
        win = MainWindow(b, start_timer=False)
        try:
            ready_with_program(win, clock, str(path))
            win.run.spin_line.setValue(11)
            win.run.confirm = lambda plan: True
            self.assertIsNotNone(win.run.request_resume())
            step(win, clock, .1)
            if timing != "during":
                b.panel_buttons(start=True)
            if fault == "disconnect":
                b.disconnect()
            else:
                b.inject_stale(True)
            if timing == "during":
                b.panel_buttons(start=True)
            if timing != "between_ticks":
                step(win, clock, .1)
            if fault == "disconnect":
                b.reconnect()
            else:
                b.inject_stale(False)
            for held in (True, True, False, False):
                b.panel_buttons(start=held)
                step(win, clock, .1)
                self.assertIs(b.snapshot.program_state, ProgramState.IDLE)
                self.assertFalse(any(r.command == "run_program" for _, r, _ in b.command_log))
            self.assertTrue(win.run.btn_cancel_resume.isEnabled())
            win.run.cancel_resume()
            step(win, clock, .1)
            self.assertIsNone(win.run.resume)
            self.assertEqual(Path(win.gate.loaded.path).read_bytes(), path.read_bytes())
            self.assertEqual(b.snapshot.program_file, win.gate.loaded.path)
            self.assertIsNotNone(win.run.request_resume())
            step(win, clock, .1)
            press_start(win, clock)
            self.assertIsNot(b.snapshot.program_state, ProgramState.IDLE)
            self.assertEqual(sum(r.command == "run_program" for _, r, _ in b.command_log), 1)
            run_to_end(win, clock)
            no_faults(b)
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

    def test_replay_circles(self):
        if not circles:
            self.skipTest("Pass --circles for proposals 42 through 44")
        for units, scale in (("G20", 1), ("G21", 25.4)):
            for direction in ("G2", "G3"):
                with self.subTest(units=units, direction=direction), tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "circle.ngc"
                    radius = .5 * scale
                    lines = [f"{units} G17 G90 G91.1 G94 G54", "T1 M6", "G43 H1",
                             f"G0 X{scale} Y{radius} Z0", f"{direction} I-{radius} F{10*scale}",
                             f"N60 I-{radius}", "M2"]
                    path.write_bytes(("\n".join(lines) + "\n").encode())
                    self.compare_circle(path, direction, units)

    def compare_circle(self, path, direction, units):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        win = MainWindow(backend, start_timer=False)
        tab = win.run

        def execute():
            press_start(win, clock)
            samples = []
            for _ in range(650):
                clock.advance(.1)
                win.tick()
                snap = backend.snapshot
                if snap.program_state == ProgramState.IDLE:
                    break
                if tab._line != 6:
                    continue
                self.assertEqual(tab.preview._hl_line, 6)
                self.assertEqual(snap.program_units, units)
                if len(samples) in (0, 75, 150):
                    log = list(backend.command_log)
                    win.units.toggle()
                    self.assertEqual(list(backend.command_log), log)
                self.assertEqual(tab.lbl_feed.text(), "254 mm/min" if win.units.is_metric else "10.0 in/min")
                x, y, z = (axis.work_in for axis in snap.axes)
                self.assertAlmostEqual(z, 0)
                # The mock follows chords with at most ten degrees per segment.
                r = math.hypot(x - .5, y - .5)
                self.assertGreaterEqual(r, .5 * math.cos(math.radians(5)) - 1e-9)
                self.assertLessEqual(r, .5 + 1e-9)
                samples.append((x, y))
            no_faults(backend)
            self.assertEqual(snap.program_state, ProgramState.IDLE)
            self.assertGreater(len(samples), 150)
            self.assertEqual(samples[0][1] > .5, direction == "G3")
            previous = sweep = 0.0
            sign = 1 if direction == "G3" else -1
            for x, y in samples:
                angle = math.atan2(y - .5, x - .5)
                delta = sign * math.remainder(angle - previous, math.tau)
                self.assertGreaterEqual(delta, -1e-9)
                self.assertLess(delta, .05)
                sweep += delta
                previous = angle
            self.assertAlmostEqual(sweep, math.tau)
            self.assertAlmostEqual(snap.axes[0].work_in, 1)
            self.assertAlmostEqual(snap.axes[1].work_in, .5)
            return samples

        try:
            ready_with_program(win, clock, str(path))
            original = win.gate.loaded
            baseline = execute()
            tab.spin_line.setValue(6)
            tab.confirm = lambda plan: True
            plan = tab.request_resume()
            self.assertIsNotNone(plan, tab.chip_resume.text())
            self.assertIn(f"N60 {direction} I", plan.body[0])
            self.assertEqual(Path(original.path).read_bytes(), path.read_bytes())
            step(win, clock, .1)
            replay = execute()
            for a, b in zip(baseline, replay, strict=True):
                self.assertAlmostEqual(a[0], b[0])
                self.assertAlmostEqual(a[1], b[1])
            self.assertEqual(sum(r.command == "run_program" for _, r, _ in backend.command_log), 2)
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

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
    circles = "--circles" in sys.argv
    if circles:
        sys.argv.remove("--circles")
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.cycle import ProgramState
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock
    from tests.gui.test_run_resume import run_to_end
    from tests.gui.test_run_resume import PROGRAM, no_faults, press_start, ready_with_program, step

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        unittest.main()
