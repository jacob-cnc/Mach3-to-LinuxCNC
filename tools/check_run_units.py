"""P8.4 full-window offline run and pause matrix with a fake clock."""
import os
from pathlib import Path
import sys
import tempfile
import unittest


class RunUnits(unittest.TestCase):
    def test_circle_plots(self):
        if not circles:
            self.skipTest("Pass --circles for proposal 42 and later")
        for code, scale in (("G20", 1), ("G21", 25.4)):
            for direction in ("G2", "G3"):
                with self.subTest(code=code, direction=direction), tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "circle.ngc"
                    path.write_bytes((f"{code} G17 G90 G91.1 G94 G54\nG0 X{2*scale} Y{scale}\n"
                                      f"{direction} I-{scale} F10\nM2\n").encode())
                    backend = MockBackend(clock=FakeClock())
                    win = MainWindow(backend, start_timer=False)
                    try:
                        self.assertTrue(win.edit.open_file(str(path)))
                        win.edit.build_preview()
                        self.assertTrue(win.edit.load_to_controller().ok)
                        win.tick()
                        for button, factor in ((win.ribbon.btn_in, 1), (win.ribbon.btn_mm, 25.4)):
                            button.click()
                            for preview in (win.edit.preview, win.run.preview):
                                curves = [item for item in preview.plot.listDataItems()
                                          if item is not preview._tool_item]
                                self.assertEqual(len(curves), 2)
                                xs, ys = curves[1].getData()
                                self.assertEqual(ys[1] > factor, direction == "G3")
                                for values in (xs, ys):
                                    self.assertAlmostEqual(min(values), 0)
                                    self.assertAlmostEqual(max(values), 2 * factor)
                                    self.assertAlmostEqual(values[0], values[-1])
                        self.assertEqual([r.command for _, r, _ in backend.command_log], ["load_program"])
                    finally:
                        win.close()
                        win.deleteLater()
                        app.processEvents()

    def check_projections(self, win, snapshot, mm):
        # Independent fixture vertices in work inches, including a negative Z leg.
        vertices = [(0, 0, 0), (.25, 0, 0), (.25, .5, 0), (.25, .5, -.125)]
        scale = 25.4 if mm else 1
        suffix = "mm" if mm else "in"
        for preview in (win.edit.preview, win.run.preview):
            for plane in ("XY", "XZ", "YZ"):
                preview.plane.setCurrentText(plane)
                self.assertEqual(preview.plane.currentText(), plane)
                curves = [item for item in preview.plot.listDataItems()
                          if item is not preview._tool_item and item not in preview._hl_items]
                self.assertEqual(len(curves), 3)
                for dimension, letter in enumerate(plane):
                    index = "XYZ".index(letter)
                    axis = preview.plot.getAxis(("bottom", "left")[dimension])
                    self.assertEqual(axis.labelText, f"{letter} ({suffix})")
                    expected = [v[index] * scale for v in vertices]
                    for i, curve in enumerate(curves):
                        points = curve.getData()[dimension]
                        for actual, target in zip(points, expected[i:i + 2], strict=True):
                            self.assertAlmostEqual(actual, target)
                    if preview is win.run.preview:
                        marker, = preview._tool_item.getData()[dimension]
                        self.assertAlmostEqual(marker, snapshot.axes[index].work_in * scale)
                        if snapshot.program_state == ProgramState.IDLE:
                            self.assertFalse(preview._hl_items)
                        else:
                            current, = preview._hl_items
                            leg = snapshot.program_line - 2
                            for actual, target in zip(current.getData()[dimension],
                                                      expected[leg:leg + 2], strict=True):
                                self.assertAlmostEqual(actual, target)

    def test_override_matrix(self):
        for code, distance, feed in (("G20", "1", "12"), ("G21", "25.4", "304.8")):
            for metric in (False, True):
                with self.subTest(code=code, metric=metric), tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "override.ngc"
                    path.write_bytes((f"{code} G90\nS1000 M3\nG1 X{distance} F{feed}\n"
                                      f"G0 Y{distance}\nM5\nM2\n").encode())
                    self.overrides(path, metric)

    def overrides(self, path, metric):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        win = MainWindow(backend, start_timer=False)

        def tick(n=1):
            for _ in range(n):
                clock.advance(.05)
                win.tick()
            return backend.snapshot

        try:
            ready(backend, clock)
            win.tick()
            if metric:
                win.ribbon.btn_mm.click()
            self.assertTrue(win.edit.open_file(str(path)))
            win.edit.build_preview()
            self.assertTrue(win.edit.load_to_controller().ok)
            tick()
            backend.panel_buttons(start=True)
            tick(4)
            backend.panel_buttons(start=False)
            self.assertEqual(tick(3).program_line, 3)
            log = list(backend.command_log)
            for feed, spindle in ((0, 50), (50, 100), (100, 120), (150, 100)):
                backend.panel_set_override("feed", feed / 100)
                backend.panel_set_override("spindle", spindle / 100)
                backend.panel_set_rapid(2)
                before = tick(6)
                win.units.toggle()
                after = tick(4)
                self.assertEqual(win.run.lbl_line.text(), "3 of 6")
                self.assertEqual(win.run.lbl_ovr.text(), f"{feed}% / {spindle}% / 25%")
                for key in ("feed", "spindle", "rapid"):
                    self.assertEqual(win.manual.ovr[key][2].text(), "ok")
                self.assertEqual(win.run.lbl_rpm.text(), f"{10 * spindle} rpm cmd")
                self.assertAlmostEqual(after.current_feed_in_min, 12 * feed / 100)
                ipm = 12 * feed / 100
                label = f"{ipm * 25.4:.0f} mm/min" if win.units.is_metric else f"{ipm:.1f} in/min"
                self.assertEqual(win.ribbon.lbl_feed.text(), "F  " + label)
                self.assertAlmostEqual(after.axes[0].machine_in - before.axes[0].machine_in,
                                       .2 * (12 / 60) * feed / 100)
                self.assertEqual(after.axes[1].machine_in, 0)
                if feed == 100:
                    backend.panel_set_feed(None)
                    backend.panel_set_spindle(None)
                    backend.panel_set_rapid(None)
                    settling = tick()
                    self.assertEqual(settling.panel.rapid_state, "settling")
                    self.assertEqual(win.manual.ovr["rapid"][2].text(), "settling: holding last")
                    self.assertEqual(settling.panel.rapid.applied, .25)
                    # Allow more than 250 ms from the first observed contact change.
                    missing = tick(7)
                    self.assertEqual(missing.panel.rapid_state, "invalid")
                    for key, applied in (("feed", 1), ("spindle", 1.2), ("rapid", .25)):
                        channel = getattr(missing.panel, key)
                        self.assertFalse(channel.valid, channel)
                        self.assertIsNone(channel.requested)
                        self.assertAlmostEqual(channel.applied, applied)
                        request, actual, status = win.manual.ovr[key]
                        self.assertEqual(request.text(), "--")
                        self.assertEqual(actual.text().strip(), f"{applied * 100:.0f} %")
                        self.assertEqual(status.text(), "invalid: holding last")
                    self.assertEqual(win.run.lbl_ovr.text(), "100% / 120% / 25%")
                    self.assertAlmostEqual(missing.axes[0].machine_in - after.axes[0].machine_in, .08)
            for _ in range(100):
                if tick().program_line == 4:
                    break
            self.assertEqual(backend.snapshot.program_line, 4)
            backend.panel_set_override("feed", 0)
            for detent, percent in enumerate((5, 25, 50, 100), 1):
                backend.panel_set_rapid(detent)
                before = tick(8)
                self.assertEqual(before.panel.rapid_state, "ok")
                win.units.toggle()
                after = tick(4)
                self.assertEqual(win.run.lbl_line.text(), "4 of 6")
                self.assertEqual(win.run.lbl_ovr.text(), f"0% / 100% / {percent}%")
                self.assertAlmostEqual(after.axes[0].machine_in, 1)
                self.assertAlmostEqual(after.axes[1].machine_in - before.axes[1].machine_in,
                                       .2 * .40 * percent / 100)
            done = tick(60)
            self.assertEqual(done.program_state, ProgramState.IDLE)
            self.assertAlmostEqual(done.axes[1].machine_in, 1)
            self.assertEqual(done.spindle_rpm_cmd, 0)
            self.assertEqual(win.run.lbl_line.text(), "- of 6")
            self.assertEqual(list(backend.command_log), log)
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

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
            if now.program_file:
                self.check_projections(win, now, mm)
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
            for line in (3, 4):
                for _ in range(40):
                    if tick().program_line == line:
                        break
                self.assertEqual(backend.snapshot.program_line, line)
                display(not win.units.is_metric)
            final = tick(15)
            self.assertEqual(final.program_state, ProgramState.IDLE)
            self.assertEqual(final.offsets, initial.offsets)
            self.assertEqual(final.tools, initial.tools)
            self.assertEqual(final.program_units, code)
            for axis, value, origin in zip(final.axes, (0.25, 0.5, -.125), (2, 2, -1), strict=True):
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
                    z = "-.125" if code == "G20" else "-3.175"
                    path.write_bytes(f"{code} G90\nG1 X{x} F{feed}\nG1 Y{y}\nG1 Z{z}\nM2\n".encode())
                    self.exercise(path, code, metric)


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
    circles = "--circles" in sys.argv
    if circles:
        sys.argv.remove("--circles")
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.cycle import ProgramState
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock, ready

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        unittest.main()
