"""P8.4 full-window offline run and pause matrix with a fake clock."""
import os
from pathlib import Path
import sys
import tempfile
import unittest


class RunUnits(unittest.TestCase):
    def exercise(self, path, code, metric):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        win = MainWindow(backend, start_timer=False)

        def tick(n=1):
            for _ in range(n):
                clock.advance(0.1)
                win.tick()
            return backend.snapshot

        def display(mm):
            before = backend.snapshot
            count = len(backend.command_log)
            (win.ribbon.btn_mm if mm else win.ribbon.btn_in).click()
            win.tick()  # same instant, so position changes cannot be attributed to elapsed time
            now = backend.snapshot
            self.assertEqual(win.units.is_metric, mm)
            self.assertEqual(len(backend.command_log), count)
            for field in ("program_units", "program_state", "program_file", "program_line",
                          "tools", "offsets", "panel"):
                self.assertEqual(getattr(now, field), getattr(before, field), field)
            for axis, old, new in zip("XYZ", before.axes, now.axes, strict=True):
                self.assertEqual(old.machine_in, new.machine_in)
                self.assertEqual(old.work_in, new.work_in)
                self.assertTrue(win.ribbon.show_work)
                expected = f"{old.work_in * 25.4:+.3f}" if mm else f"{old.work_in:+.4f}"
                self.assertEqual(win.ribbon.dro[axis].text(), expected)

        try:
            self.assertTrue(backend.estop_reset().ok)
            self.assertTrue(backend.machine_on().ok)
            self.assertTrue(backend.home_all().ok)
            initial = tick(14)
            self.assertTrue(initial.all_homed)
            self.assertTrue(backend.mdi("G0 X2 Y2 Z-1").ok)
            tick(80)
            for axis in range(3):
                self.assertTrue(backend.touch_off(axis, 0.0).ok)
            initial = tick()
            for axis, origin in zip(initial.axes, (2, 2, -1), strict=True):
                self.assertAlmostEqual(axis.machine_in, origin)
                self.assertAlmostEqual(axis.work_in, 0)
            display(metric)
            self.assertTrue(win.edit.open_file(str(path)))
            win.edit.build_preview()
            self.assertTrue(win.edit.load_to_controller().ok)
            tick()
            backend.panel_buttons(start=True)
            tick(2)
            backend.panel_buttons(start=False)
            active = tick(3)
            self.assertEqual(active.program_state, ProgramState.RUNNING, win.manual.lbl_start_gate.text())
            self.assertEqual(active.program_units, code)
            display(not metric)
            backend.panel_buttons(pause=True)
            tick(2)
            backend.panel_buttons(pause=False)
            held = tick(2)
            self.assertEqual(held.program_state, ProgramState.PAUSED)
            self.assertGreater(held.axes[0].work_in, 0)
            self.assertLess(held.axes[0].work_in, 0.25)
            display(metric)
            display(not metric)
            self.assertEqual(tick(3).axes[0].work_in, held.axes[0].work_in)
            backend.panel_buttons(start=True)
            tick(2)
            backend.panel_buttons(start=False)
            self.assertEqual(tick().program_state, ProgramState.RUNNING)
            display(metric)
            final = tick(55)
            self.assertEqual(final.program_state, ProgramState.IDLE)
            self.assertEqual(final.offsets, initial.offsets)
            self.assertEqual(final.tools, initial.tools)
            self.assertEqual(final.program_units, code)
            for axis, value, origin in zip(final.axes, (0.25, 0.5, 0), (2, 2, -1), strict=True):
                self.assertAlmostEqual(axis.work_in, value)
                self.assertAlmostEqual(axis.machine_in, origin + value)
            display(not metric)
            self.assertEqual([r.command for _, r, _ in backend.command_log].count("run_program"), 1)
            self.assertEqual(Path(win.gate.loaded.path).read_bytes(), path.read_bytes())
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

    def test_matrix(self):
        for code, x, y, feed in (("G20", ".25", ".5", "10"), ("G21", "6.35", "12.7", "254")):
            for metric in (False, True):
                with self.subTest(code=code, metric=metric), tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "offline.ngc"
                    path.write_bytes(f"{code} G90\nG1 X{x} F{feed}\nG1 Y{y}\nM2\n".encode())
                    self.exercise(path, code, metric)


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.cycle import ProgramState
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        unittest.main()
