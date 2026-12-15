"""Time a large resume review with a simulated Start. Offline mock only."""
import os
from pathlib import Path
import sys
import tempfile
import time


def measure(app, folder):
    path = folder / "review.ngc"
    text = PROGRAM.replace("G1 Y1.0", "G1 X1.75 F20\n" * 50000 + "G1 Y1.0")
    target = text.splitlines().index("G1 Y1.0") + 1
    path.write_text(text)
    clock = FakeClock()
    backend = MockBackend(clock=clock)
    window = MainWindow(backend, start_timer=False)
    timer = QTimer(window)
    try:
        window.show()
        app.processEvents()
        ready_with_program(window, clock, str(path))
        backend.mode = OperatingMode.SIM  # enforce the subset on this mock
        window.tick()
        window.run.spin_line.setValue(target)
        shown = []
        window.run.confirm = lambda plan: shown.append(plan.line) or False
        app.processEvents()
        app.processEvents()
        prior = list(backend.command_log)
        counter = backend.snapshot.pending_start_request
        stamps = []

        def tick():
            stamps.append(time.monotonic())
            if len(stamps) in (2, 6):
                backend.panel_buttons(start=len(stamps) == 2)
            clock.advance(.02)
            window.tick()

        timer.timeout.connect(tick)
        stamps.append(time.monotonic())
        timer.start(20)
        window.run.request_resume()
        timer.stop()
        stamps.append(time.monotonic())
        gap = max(b - a for a, b in zip(stamps, stamps[1:]))
        print(f"{len(stamps)-2} ticks in {stamps[-1]-stamps[0]:.3f}s, max gap {gap:.3f}s")
        if shown != [target] or len(stamps) <= 7:
            raise ValueError("Review did not reach the target with enough GUI updates")
        if backend.snapshot.pending_start_request != counter + 1:
            raise ValueError("Expected one mock panel Start")
        if backend.command_log != prior or backend.snapshot.program_state is not ProgramState.IDLE:
            raise ValueError("Unexpected dispatch during review")
    finally:
        timer.stop()
        window.close()


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("Run python -B tools/check_resume_polling.py TRUSTED_GUI_ROOT")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(Path(sys.argv.pop()).resolve(strict=True)))
    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow
    from machine.cycle import ProgramState
    from machine.interface import OperatingMode
    from machine.mock_backend import MockBackend
    from tests.conftest import FakeClock
    from tests.gui.test_run_resume import PROGRAM, ready_with_program

    app = QApplication([])
    with tempfile.TemporaryDirectory() as folder:
        tempfile.tempdir = folder
        measure(app, Path(folder))
