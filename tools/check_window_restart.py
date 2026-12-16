"""Offline full-window restart acceptance. Pass a trusted GUI checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

DATA = b"G21\nM2\n"


def history_check(window, app, folder, phase):
    """Keep the saved record separate from a new display session."""
    check = unittest.TestCase()
    tab = window.diagnostics
    editor = window.edit
    window.tabs.setCurrentWidget(editor)
    app.processEvents()
    settings = editor._layout_settings
    check.assertTrue(Path(settings.fileName()).resolve().is_relative_to(Path(folder).resolve()))
    # The new backend reports the still-present limit again, with no old rows.
    check.assertEqual(tab.log.rowCount(), 1)
    check.assertEqual(tab.log.item(0, 4).text(), "Y limit switch made: machine off")
    check.assertFalse(editor.text().strip())
    logs = Path(folder) / "Industry Mill Logs"
    if phase == "restart":
        check.assertEqual(settings.allKeys(), ["editorPercent"])
        expected = int(settings.value("editorPercent"))
        left, right = editor.split.sizes()
        check.assertAlmostEqual(left * 100 / (left + right), expected, delta=2)
        check.assertAlmostEqual(expected, 63, delta=2)
        saved, = logs.glob("*.json")
        data = json.loads(saved.read_bytes())
        check.assertNotEqual(data["display_session"], tab._session)
        check.assertEqual(data["rows"][-1]["detail"], "before restart")
        check.assertEqual(data["missing_rows"], 0)
        check.assertEqual(data["discarded_status_changes"], 0)
        check.assertEqual(data["status_changes"][-1]["mode"], "offline")
        return
    editor.set_text("(temporary draft)")
    editor.split.moveSplitter(round(sum(editor.split.sizes()) * .63), 1)
    app.processEvents()
    tab.add_controller_message("before restart")
    tab.save_log.click()
    check.assertEqual(len(list(logs.glob("*.json"))), 1)
    tab.add_controller_message("unsaved")


def child(gui, folder, phase, history=False):
    tempfile.tempdir = folder
    sys.path.insert(0, gui)
    from PyQt5.QtCore import QSettings
    from PyQt5.QtWidgets import QApplication
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, folder)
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
    if history:
        history_check(window, app, folder, phase)
    if phase != "restart":
        window.units.toggle()
        check.assertTrue(window.units.is_metric)
        result = window.gate.load(DATA, "restart.ngc")
        check.assertTrue(result.ok, str(result))
        window.tick()
        check.assertEqual(backend.snapshot.program_file, window.gate.loaded.path)
        check.assertEqual(len(backend.command_log), 1)
        if history:
            # Synthetic pass marker in a disposable offline process only.
            # Never start a program or contact an interpreter here.
            window.gate.passed = window.gate.identity(backend.snapshot)
            check.assertIsNotNone(window.gate.passed)
        if phase == "abrupt":
            os._exit(73)  # bypass Qt closeEvent and Python cleanup in this child only
    window.close()
    app.processEvents()
    check.assertEqual(len(backend.command_log), int(phase != "restart"))


def run(gui, history=False):
    for phase in ("normal", "abrupt"):
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=folder,
                       USERPROFILE=folder, XDG_CONFIG_HOME=folder, APPDATA=folder,
                       LOCALAPPDATA=folder, XDG_DATA_HOME=folder)
            saved = None
            for step in (phase, "restart"):
                result = subprocess.run(
                    [sys.executable, "-IB", str(Path(__file__).resolve()), gui, folder, step, str(int(history))],
                    cwd=folder, env=env, timeout=60)
                if result.returncode != (73 if step == "abrupt" else 0):
                    raise SystemExit(f"{phase}/{step} failed with {result.returncode}")
                if history:
                    log, = (Path(folder) / "Industry Mill Logs").glob("*.json")
                    if saved is not None and log.read_bytes() != saved:
                        raise SystemExit("Restart changed exported log")
                    saved = log.read_bytes()
                files = list(Path(folder).rglob("restart-*.ngc"))
                if len(files) != 1 or files[0].read_bytes() != DATA:
                    raise SystemExit(f"{phase}/{step} unexpected staged program")
            print(f"{phase} restart passed with retained snapshot and active mock limit")


if __name__ == "__main__":
    if len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == "--history"):
        run(str(Path(sys.argv[1]).resolve(strict=True)), len(sys.argv) == 3)
    elif len(sys.argv) == 5 and sys.argv[3] in ("normal", "abrupt", "restart"):
        child(*sys.argv[1:4], bool(int(sys.argv[4])))
    else:
        sys.exit("Usage: python tools/check_window_restart.py GUI_ROOT [--history]")
