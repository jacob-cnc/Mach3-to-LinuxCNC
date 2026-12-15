"""Full-window mock recovery using the normal tick path and no hardware."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from dataclasses import replace
from unittest.mock import patch


class Recovery(unittest.TestCase):
    def test_no_first_sample(self):
        backend = MockBackend(clock=FakeClock())
        missing = replace(backend.snapshot, connected=True, freshness=Freshness.MISSING)
        with patch.object(backend, "poll", return_value=missing):
            win = MainWindow(backend, start_timer=False)
            self.addCleanup(win.close)
            win.units.toggle()
            win.tick()
            self.assertEqual(win.ribbon.chip_link.text(), "MISSING")
            self.assertTrue(all(label.text() == "--" for label in win.ribbon.dro.values()))
            self.assertIn("Commands locked", win.manual.lbl_start_gate.text())
            self.assertEqual(win.run.lbl_feed.text(), "--")
            self.assertEqual(win.tools.lbl_spindle_tool.text(), "--")
            self.assertEqual(win.tools.table.rowCount(), 0)
            self.assertEqual(win.offsets.lbl_active.text(), "--")
            diag = win.diagnostics
            self.assertIn("missing", diag.link_note.text().lower())
            for row in diag._row.values():
                self.assertEqual(diag.table.item(row, 4).text(), "")
                self.assertEqual(diag.table.item(row, 5).text(), "--")
        win.tick()
        self.assertEqual(win.ribbon.chip_link.text(), "LINK OK")
        self.assertEqual(win.tools.editor_entry(), backend.snapshot.tools[0])
        self.assertEqual(win.offsets.lbl_active.text(), backend.snapshot.active_wcs)
        self.assertTrue(all(label.text() != "--" for label in win.ribbon.dro.values()))
        self.assertFalse(backend.command_log)

    def test_attach_existing_program(self):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        backend.poll()
        for command in (backend.estop_reset, backend.machine_on, backend.home_all):
            self.assertTrue(command().ok)
        clock.advance(2)
        backend.poll()
        path = Path(tempfile.gettempdir()) / "existing.ngc"
        path.write_bytes(b"G21\nM2\n")
        self.assertTrue(backend.load_program(str(path)).ok)
        backend._start_request = 7
        before = list(backend.command_log)
        win = MainWindow(backend, start_timer=False)
        self.addCleanup(win.close)
        win.tick()
        self.assertTrue(backend.snapshot.all_homed)
        self.assertTrue(win.run.listing.toPlainText().startswith("G21"))
        self.assertIsNone(win.gate.loaded)
        self.assertIsNone(win.gate.passed)
        self.assertFalse(win.run.btn_run_from.isEnabled())
        label = win.manual.lbl_start_gate
        self.assertNotIn("Start refused", label.text())
        backend.disconnect()
        win.tick()
        backend._start_request += 1
        backend.reconnect()
        win.tick()
        self.assertNotIn("Start refused", label.text())
        backend._start_request += 1
        win.tick()
        self.assertIn("this session", label.text())
        self.assertNotIn("G20/G21", label.text())
        self.assertEqual(before, backend.command_log)

    def test_link_sequence(self):
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        win = MainWindow(backend, start_timer=False)
        self.addCleanup(win.close)
        manual = win.manual
        diag = win.diagnostics
        for sid in ("I12", "I13"):
            backend.set_probe(sid, ProbeInput(present=True))
        backend.sim_stray.add("I12")
        backend.inject_limit(1, True)
        before = list(backend.command_log)

        def tick(link):
            clock.advance(0.1)
            win.tick()
            self.assertEqual(win.ribbon.chip_link.text(), link)
            ribbon = win.ribbon
            self.assertEqual("last received" in ribbon.dro_caption.text(), link != "LINK OK")
            self.assertEqual(ribbon.chip_power.text() == "UNKNOWN", link != "LINK OK")
            self.assertEqual(ribbon.chip_state.text() == "UNKNOWN", link != "LINK OK")
            self.assertEqual(ribbon.chip_gunits.text() == "--", link != "LINK OK")
            self.assertEqual("--" in ribbon.lbl_tool.text(), link != "LINK OK")
            self.assertEqual(backend.command_log, before)
            run = win.run
            self.assertEqual(run.preview._tool is None, link != "LINK OK")
            self.assertEqual(run.btn_single.isEnabled(), link == "LINK OK")
            self.assertEqual(manual.btn_single.isEnabled(), run.btn_single.isEnabled())
            self.assertEqual(manual.btn_single.isChecked(), run.btn_single.isChecked())
            self.assertEqual(manual.chip_prog.text() == "UNKNOWN", link != "LINK OK")
            self.assertEqual(win.tools.table.rowCount(), len(backend.snapshot.tools)
                             if link == "LINK OK" else 0)
            self.assertEqual(win.tools.lbl_tlo.text(), win.offsets.lbl_tlo.text())
            if link != "LINK OK":
                self.assertEqual(win.tools.lbl_tlo.text(), "--")
                self.assertFalse(win.tools.btn_change.isEnabled())
            for _, applied, _ in manual.ovr.values():
                self.assertEqual(applied.text() == "--", link != "LINK OK")
            self.assertEqual(run.chip_resume.isHidden(), link != "LINK OK")
            if link != "LINK OK":
                self.assertEqual(run.lbl_feed.text(), "--")
                self.assertEqual(run.lbl_ovr.text(), "--")
            for sid, reading, label in (("I12", "triggered", "contact"),
                                        ("I13", "present", "ready, no contact")):
                expected = label if link == "LINK OK" else "unavailable"
                self.assertEqual(manual.probe_rows[sid].text(), expected)
                self.assertEqual(win.probing.device_chips[sid].text(), expected)
                value = {"LINK OK": reading, "STALE": "stale: " + reading, "NO LINK": "--"}[link]
                self.assertEqual(diag.table.item(diag._row[sid], 5).text(), value)
            if link == "LINK OK":
                self.assertEqual(manual.homed_chips[1].text(), "Y LIMIT")
            else:
                self.assertFalse(manual.btn_override.isEnabled())
                self.assertFalse(manual.btn_home.isEnabled())
                self.assertIn("unavailable", manual.lbl_limits.text())
                self.assertEqual(manual.homed_chips[1].text(), "Y ?")
            with self.subTest(link=link):
                self.assertEqual("Commands locked" in manual.lbl_start_gate.text(), link != "LINK OK")

        tick("LINK OK")
        backend.inject_stale(True)
        tick("STALE")
        backend.disconnect()
        tick("NO LINK")
        backend.inject_stale(False)
        backend.reconnect()
        tick("LINK OK")
        tick("LINK OK")


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.interface import Freshness, ProbeInput
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        unittest.main()
