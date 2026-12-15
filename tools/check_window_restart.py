"""Offline full-window restart acceptance. Pass a trusted GUI checkout."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

DATA = b"G21\nM2\n"


def child(gui, folder, phase):
    tempfile.tempdir = folder
    sys.path.insert(0, gui)
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.mock_backend import MockBackend
    from machine.units import DisplayUnits

    check = unittest.TestCase()
    app = QApplication([])
    backend = MockBackend()
    # Simulate an external condition still present when the display returns.
    backend.inject_limit(1, True)
    window = MainWindow(backend, start_timer=False)
    window.show()
    app.processEvents()
    window.tick()
    check.assertIs(window.units.units, DisplayUnits.INCH)
    check.assertIsNone(window.gate.loaded)
    check.assertIsNone(window.gate.passed)
    check.assertFalse(backend.snapshot.program_file)
    check.assertFalse(backend.command_log)
    check.assertEqual(window.manual.homed_chips[1].text(), "Y LIMIT")
    if phase != "restart":
        window.units.toggle()
        check.assertTrue(window.units.is_metric)
        result = window.gate.load(DATA, "restart.ngc")
        check.assertTrue(result.ok, str(result))
        window.tick()
        check.assertEqual(backend.snapshot.program_file, window.gate.loaded.path)
        check.assertEqual(len(backend.command_log), 1)
        if phase == "abrupt":
            os._exit(73)  # bypass Qt closeEvent and Python cleanup in this child only
    window.close()
    app.processEvents()
    check.assertEqual(len(backend.command_log), int(phase != "restart"))


def run(gui):
    for phase in ("normal", "abrupt"):
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=folder,
                       USERPROFILE=folder, XDG_CONFIG_HOME=folder, APPDATA=folder,
                       LOCALAPPDATA=folder, XDG_DATA_HOME=folder)
            for step in (phase, "restart"):
                result = subprocess.run(
                    [sys.executable, "-IB", str(Path(__file__).resolve()), gui, folder, step],
                    cwd=folder, env=env, timeout=60)
                if result.returncode != (73 if step == "abrupt" else 0):
                    raise SystemExit(f"{phase}/{step} failed with {result.returncode}")
                files = list(Path(folder).rglob("restart-*.ngc"))
                if len(files) != 1 or files[0].read_bytes() != DATA:
                    raise SystemExit(f"{phase}/{step} unexpected staged program")
            print(f"{phase} restart passed with retained snapshot and active mock limit")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        run(str(Path(sys.argv[1]).resolve(strict=True)))
    elif len(sys.argv) == 4 and sys.argv[3] in ("normal", "abrupt", "restart"):
        child(*sys.argv[1:])
    else:
        sys.exit("Usage: python tools/check_window_restart.py GUI_ROOT")
