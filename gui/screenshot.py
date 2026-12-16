"""Offscreen screenshots for documentation (QT_QPA_PLATFORM=offscreen)."""

from __future__ import annotations

import os
import time

from PyQt5.QtWidgets import QApplication

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO_PROGRAM = os.path.join(ROOT, "examples", "demo_pocket_outline.ngc")


def settle(win, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.02)
        win.tick()


def run_demo(win) -> None:
    """Offline demo state: machine on, homed, program loaded, wheel jogged."""
    b = win.backend
    b.estop_reset()
    b.machine_on()
    b.home_all()
    settle(win, 1.3)
    # Keep the demo datum within a short mock move of positive-end home.
    b.mdi("G0 X13 Y9 Z-1")
    settle(win, 5.0)
    if not b.snapshot.at_rest or any(abs(a.machine_in - expected) > 1e-5
                                     for a, expected in zip(b.snapshot.axes, (13, 9, -1))):
        raise RuntimeError("Offline demo did not reach its work datum")
    for axis in range(3):
        b.touch_off(axis, 0.0)
    win.sim_panel.knob.setCurrentIndex(2)       # throw 3, via the on-screen knob
    settle(win, 0.35)                           # selector must settle before wheels act
    b.panel_turn(0, 25)
    b.panel_turn(1, 12)
    settle(win, 1.5)
    win.edit.open_file(DEMO_PROGRAM)
    win.edit.load_to_controller()
    win.edit.build_preview()
    settle(win, 0.2)


def capture(win, path: str, demo: bool = False, tab: str = "Manual") -> str:
    win.resize(1920, 1080)
    win.show()
    if demo:
        run_demo(win)
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == tab:
            win.tabs.setCurrentIndex(i)
    settle(win, 0.1)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    win.grab().save(path)
    return path
