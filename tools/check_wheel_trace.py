"""P6.4 deterministic full-window wheel comparisons. Offline mock only."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

# Independently recorded mock response per count. Never use for live setup.
SCALE = {"incremental": (.0001, .001, .01, .1), "velocity": (.0005, .002, .01, .04)}


class WheelTrace(unittest.TestCase):
    def test_optional_devices_and_manual_setup(self):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        ready(backend, clock)
        win = MainWindow(backend, start_timer=False)
        try:
            win.tick()
            for sid in ("I12", "I13"):
                self.assertFalse(backend.snapshot.probes[sid].present)
                for rows in (win.manual.probe_rows, win.probing.device_chips):
                    self.assertEqual(rows[sid].text(), "not installed")
            self.assertFalse(win.probing.btn_probe.isEnabled())
            self.assertFalse(win.probing.btn_measure_tool.isEnabled())
            with tempfile.TemporaryDirectory() as tmp:
                first, other = [Path(tmp) / name for name in ("one.ngc", "two.ngc")]
                first.write_bytes(b"G20 G90\nG1 X0.1 F10\nM2\n")
                other.write_bytes(b"G21 G90\nG1 X5 F100\nM2\n")
                self.assertTrue(win.edit.open_file(str(first)))
                self.assertTrue(win.edit.load_to_controller().ok)
                win.tick()
                selected = backend.snapshot.program_file
                before = backend.snapshot
                count = len(backend.command_log)
                for axis, value in enumerate((.125, .25, -.125)):
                    win.manual.touch_entries[axis].set_value_in(value)
                    button = win.manual.touch_buttons[axis]
                    self.assertTrue(button.isEnabled())
                    button.click()
                    win.tick()
                    pos = backend.snapshot.axes[axis]
                    self.assertAlmostEqual(pos.work_in, value)
                    self.assertEqual(pos.machine_in, before.axes[axis].machine_in)
                self.assertTrue(win.edit.open_file(str(other)))
                win.edit.build_preview()
                win.tick()
                self.assertTrue(win.edit.preview_current())
                self.assertEqual(backend.snapshot.program_file, selected)
                self.assertEqual(Path(selected).read_bytes(), first.read_bytes())
                self.assertEqual([r.command for _, r, _ in list(backend.command_log)[count:]],
                                 ["touch_off"] * 3)
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

    def test_offline_banner_and_increment(self):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        win = MainWindow(backend, start_timer=False)
        try:
            win.show()
            app.processEvents()
            self.assertTrue(win.ribbon.btn_in.isChecked())
            self.assertFalse(backend.command_log)
            for index in range(win.tabs.count()):
                win.tabs.setCurrentIndex(index)
                app.processEvents()
                self.assertTrue(win.ribbon.banner.isVisible())
                self.assertIn("OFFLINE MOCK", win.ribbon.banner.text())
            win.tabs.setCurrentWidget(win.manual)
            ready(backend, clock)
            self.assertTrue(backend.set_jog_mode(JogMode.INCREMENTAL).ok)
            backend.panel_set_knob(2)
            run(backend, clock, .3)
            win.tick()
            before = backend.snapshot
            log = list(backend.command_log)
            label = win.manual.lbl_per_count
            self.assertTrue(label.isVisible())
            self.assertEqual(label.text(), "0.001 in per count")
            for button, expected in ((win.ribbon.btn_mm, "0.0254 mm per count"),
                                     (win.ribbon.btn_in, "0.001 in per count")):
                button.click()
                win.tick()
                self.assertEqual(label.text(), expected)
                self.assertEqual(backend.snapshot.panel, before.panel)
                self.assertEqual(backend.snapshot.axes, before.axes)
                self.assertEqual(list(backend.command_log), log)
            backend.panel_turn(0, 1)
            after = run(backend, clock, .3)
            self.assertAlmostEqual(after.axes[0].machine_in - before.axes[0].machine_in, .001)
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

    def trace(self, axis, mode, position, switch, clipped=None, *, reverse=False):
        clock = FakeClock()
        b = MockBackend(clock=clock)
        ready(b, clock)
        if reverse:
            self.assertTrue(b.mdi("G20 G90 G0 X1 Y1 Z-1").ok)
            setup = run(b, clock, 4.)
            self.assertTrue(setup.at_rest)
            self.assertEqual([a.machine_in for a in setup.axes], [1., 1., -1.])
        self.assertTrue(b.set_jog_mode(mode).ok)
        b.panel_set_knob(position)
        run(b, clock, .3)
        win = MainWindow(b, start_timer=False)
        try:
            self.assertIs(b.mode, OperatingMode.OFFLINE)
            if switch == "mm-in":
                win.ribbon.btn_mm.click()
            before = b.snapshot
            self.assertIs(before.panel.jog_mode, mode)
            valid = position <= 4
            self.assertEqual(before.panel.knob_state, "ok" if valid else "reserved")
            scale = SCALE[mode.value][position - 1] if valid else None
            # Keep the velocity request inside every mock travel envelope.
            count = 3 if mode is JogMode.INCREMENTAL else (400, 100, 20, 5, 10, 10)[position - 1]
            if clipped is not None:
                count = 300
            if (axis == 2) != reverse:
                count = -count
            log = list(b.command_log)
            b.panel_turn(axis, count)
            trace = []

            def sample(dt, paint=False):
                clock.advance(dt)
                if paint:
                    win.tick()
                else:
                    b.poll()
                s = b.snapshot
                for i, a in enumerate(s.axes):
                    if i != axis or not valid:
                        self.assertEqual(a, before.axes[i])
                self.assertEqual(s.offsets, before.offsets)
                self.assertEqual(s.tools, before.tools)
                trace.append((s.axes, s.panel, s.pending_start_request))
                return s.axes[axis]

            first = sample(.001, True)
            self.assertEqual(first.moving, valid)
            if valid:
                expected = count * scale if clipped is None else clipped
                self.assertAlmostEqual(b._axes[axis].target - before.axes[axis].machine_in,
                                       expected, places=10)
            if switch:
                (win.ribbon.btn_mm if switch == "in-mm" else win.ribbon.btn_in).click()
                self.assertEqual(win.units.is_metric, switch == "in-mm")
            sample(.001, True)
            if valid:
                self.assertIn(win.units.increment(scale), win.manual.lbl_per_count.text())
            else:
                self.assertIn("inhibited", win.manual.lbl_per_count.text())
                b.panel_set_knob(2)
            for i in range(75):
                last = sample(.02, i in (4, 5, 15, 74))
            self.assertFalse(last.moving)
            delta = last.machine_in - before.axes[axis].machine_in
            if not valid:
                self.assertEqual(b.snapshot.panel.knob_detent, 2)
                self.assertEqual(delta, 0)
            elif mode is JogMode.INCREMENTAL:
                self.assertAlmostEqual(delta, count * scale, places=10)
            else:
                self.assertGreater(delta / count, 0)
                self.assertLess(delta / count, scale)
            for _ in range(10):
                self.assertEqual(sample(.02), last)
            self.assertEqual(b.command_log, log)
            return trace
        finally:
            win.close()
            win.deleteLater()
            app.processEvents()

    def test_clipped_velocity_request(self):
        for axis, limit in ((1, 11.5), (2, -3.0)):
            baseline = self.trace(axis, JogMode.VELOCITY, 4, None, limit)
            for switch in ("in-mm", "mm-in"):
                self.assertEqual(self.trace(axis, JogMode.VELOCITY, 4, switch, limit), baseline)

    def test_all_wheels(self):
        self.compare_wheels(reverse=False)

    def test_opposite_directions(self):
        self.compare_wheels(reverse=True)

    def compare_wheels(self, reverse):
        for axis in range(3):
            for mode in (JogMode.INCREMENTAL, JogMode.VELOCITY):
                for position in range(1, 7):
                    with self.subTest(axis=axis, mode=mode, position=position):
                        baseline = self.trace(axis, mode, position, None, reverse=reverse)
                        for switch in ("in-mm", "mm-in"):
                            self.assertEqual(self.trace(axis, mode, position, switch,
                                                        reverse=reverse), baseline,
                                             f"changed trace with {switch}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python tools/check_wheel_trace.py TRUSTED_GUI_ROOT")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop()).resolve(strict=True)))
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.interface import OperatingMode
    from machine.jog import JogMode
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock, ready, run

    app = QApplication([])
    with tempfile.TemporaryDirectory() as folder:
        tempfile.tempdir = folder
        unittest.main()
