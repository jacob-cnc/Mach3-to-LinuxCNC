"""Program-runtime status shared by the Run tab: override readouts and the
cabinet Start/Pause lamps. Display only; nothing here sends a command.

Moved from the Manual tab (Jacob, 2026-12-16): Manual is for setup work, and
runtime items belong on Run. The overrides are set by panel knobs, so the
screen shows them large and simple: the applied value, the requested value
under it, and one status chip.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QWidget

from gui.colors import COLORS
from gui.components.widgets import MONO, Chip, Lamp, Section, caption
from machine.interface import MachineSnapshot, OperatingMode

OVERRIDES = (("feed", "Feed  (P03)"), ("spindle", "Spindle  (P04)"), ("rapid", "Rapid  (P05)"))


class OverridePanel(Section):
    """Feed, spindle and rapid overrides. ``ovr[key] = (requested, applied, chip)``."""

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__("Overrides  (set on the panel)", parent)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(2)
        self.ovr = {}
        for col, (key, label) in enumerate(OVERRIDES):
            head = caption(label)
            head.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            app = QLabel("--")
            app.setAlignment(Qt.AlignCenter)
            app.setStyleSheet(f"color: {COLORS['text_primary']}; font-family: {MONO};"
                              f" font-size: 18pt; font-weight: bold;")
            req = caption("")
            req.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            chip = Chip("", "idle")
            chip.setMinimumHeight(26)
            top = QHBoxLayout()
            top.addWidget(head, 1)
            top.addWidget(req)
            grid.addLayout(top, 0, col)
            grid.addWidget(app, 1, col)
            grid.addWidget(chip, 2, col)
            self.ovr[key] = (req, app, chip)
        self.body.addLayout(grid)

    def update_snapshot(self, s: MachineSnapshot, unavailable: str) -> None:
        p = s.panel
        for key, ch in (("feed", p.feed), ("spindle", p.spindle), ("rapid", p.rapid)):
            req, app, chip = self.ovr[key]
            if unavailable:
                req.setText("--")
                app.setText("--")
                chip.set("unavailable", "warn")
                continue
            req.setText("--" if ch.requested is None else f"{ch.requested * 100:5.0f} %")
            # (the knob request; the large figure is what the controller applies)
            req.setToolTip("Requested by the panel knob")
            app.setText("--" if ch.applied is None else f"{ch.applied * 100:5.0f} %")
            if key == "rapid" and p.rapid_state == "settling":
                chip.set("settling: holding last", "warn")
            elif key == "rapid" and p.rapid_state == "reserved":
                chip.set("unassigned position: Start blocked", "error")
            elif ch.applied is None:
                chip.set("applied unavailable", "warn")
            elif ch.stale:
                chip.set("stale", "warn")
            elif not ch.valid:
                chip.set("invalid: holding last", "error")
            else:
                chip.set("ok", "ok")


class CabinetLamps(QWidget):
    """Cabinet Start (I10) and Pause (I11) contacts, independent of the 7I73."""

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(caption("Cabinet buttons"))
        self.lamp_start = Lamp("START ?")
        self.lamp_pause = Lamp("PAUSE ?")
        row.addWidget(self.lamp_start)
        row.addWidget(self.lamp_pause)
        row.addStretch(1)

    def update_snapshot(self, s: MachineSnapshot, unavailable: str) -> None:
        p = s.panel
        for lamp, label, pin, pressed, color in (
                (self.lamp_start, "START", "cycle-start", p.start_pressed, "status_ok"),
                (self.lamp_pause, "PAUSE", "cycle-pause", p.pause_pressed, "status_warning")):
            readable = not unavailable and (s.mode is OperatingMode.OFFLINE or any(
                sample.name == pin and sample.bound and sample.value is not None
                for sample in s.hal_pins))
            state = ("pressed" if pressed else "released") if readable else "unavailable"
            lamp.setText(label if readable else label + " ?")
            lamp.setToolTip(f"{pin} {state}")
            lamp.setAccessibleName(f"{label} {state}")
            lamp.set(readable and pressed, color)
