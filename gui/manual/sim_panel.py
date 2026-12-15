"""On-screen stand-in for the fixed 7I73 panel. OFFLINE MODE ONLY.

Drives MockBackend.panel_* and fault injection. It is never constructed for
SIM or LIVE (main_window checks the backend type), so no on-screen control can
impersonate a physical wheel or button on a real machine.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDial, QGridLayout, QHBoxLayout, QLabel, QSlider,
    QVBoxLayout, QWidget,
)

from gui.colors import COLORS
from gui.components.widgets import Section, big_button, caption
from machine.constants import RAPID_SELECT_CODES
from machine.interface import ProbeInput, StatusInput
from machine.jog import KNOB_DETENTS
from machine.mock_backend import MockBackend
from machine.panel_decode import RESERVED_CODES, SELECTOR_THROWS, code_contacts

DIAL_STEPS = 100        # one revolution of the on-screen dial = 100 counts


# Offline: machine Z (gauge line) at which the work probe touches the part.
SIM_PART_TOP_Z = -1.5


class WheelDial(QWidget):
    """Wrapping dial: each step is one wheel count, like a detented MPG."""

    def __init__(self, backend: MockBackend, axis: int, letter: str) -> None:
        super().__init__()
        self.backend, self.axis = backend, axis
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lab = QLabel(f"MPG {letter}")
        lab.setAlignment(Qt.AlignCenter)
        lab.setStyleSheet(f"color: {COLORS['tab_active']}; font-weight: bold;")
        self.dial = QDial()
        self.dial.setRange(0, DIAL_STEPS - 1)
        self.dial.setWrapping(True)
        self.dial.setNotchesVisible(True)
        self.dial.setFixedSize(84, 84)
        self._last = 0
        self.dial.valueChanged.connect(self._turned)
        row = QHBoxLayout()
        for n in (-10, -1, 1, 10):
            b = big_button(f"{n:+d}")
            b.setMinimumWidth(24)
            b.setMinimumHeight(30)
            b.setStyleSheet(b.styleSheet() + "QPushButton { padding: 2px 0px; font-size: 8pt; }")
            b.setObjectName(f"wheel{letter}{n:+d}")
            b.clicked.connect(lambda _=False, n=n: self.backend.panel_turn(self.axis, n))
            row.addWidget(b)
        lay.addWidget(lab)
        lay.addWidget(self.dial, 0, Qt.AlignCenter)
        lay.addLayout(row)

    def _turned(self, v: int) -> None:
        d = v - self._last
        half = DIAL_STEPS // 2
        d = ((d + half) % DIAL_STEPS) - half
        self._last = v
        if d:
            self.backend.panel_turn(self.axis, d)


class SimPanel(QWidget):
    def __init__(self, backend: MockBackend, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        sec = Section("Simulated panel (offline)")
        wheels = QHBoxLayout()
        self.dials = [WheelDial(backend, i, l) for i, l in enumerate("XYZ")]
        for d in self.dials:
            wheels.addWidget(d)
        sec.body.addLayout(wheels)

        grid = QGridLayout()
        self.knob = QComboBox()
        for d in KNOB_DETENTS:
            self.knob.addItem(f"Throw {d.id}", code_contacts(d.id))
        for t in RESERVED_CODES:
            self.knob.addItem(f"Throw {t} (unassigned)", code_contacts(t))
        self.knob.addItem("Open (between throws)", code_contacts(None))
        self.knob.addItem("Two contacts closed", (True, True) + (False,) * (SELECTOR_THROWS - 2))
        self.knob.setCurrentIndex(1)
        self.knob.currentIndexChanged.connect(
            lambda i: backend.panel_set_knob_contacts(self.knob.itemData(i)))
        grid.addWidget(caption("Jog knob P06"), 0, 0)
        grid.addWidget(self.knob, 0, 1)

        self.feed = self._pot(backend.panel_set_feed, 0.5)        # center detent
        self.spindle = self._pot(backend.panel_set_spindle, 0.5)
        grid.addWidget(caption("Feed P03"), 1, 0)
        grid.addWidget(self.feed[0], 1, 1)
        grid.addWidget(self.feed[1], 1, 2)
        grid.addWidget(caption("Spindle P04"), 2, 0)
        grid.addWidget(self.spindle[0], 2, 1)
        grid.addWidget(self.spindle[1], 2, 2)
        self.rapid = QComboBox()
        for code, frac in RAPID_SELECT_CODES.items():
            self.rapid.addItem(f"Throw {code}: {frac * 100:.0f} %", code_contacts(code))
        for t in RESERVED_CODES:
            self.rapid.addItem(f"Throw {t} (unassigned)", code_contacts(t))
        self.rapid.addItem("Open (between throws)", code_contacts(None))
        self.rapid.addItem("Two contacts closed",
                           (False, False, True, True) + (False,) * (SELECTOR_THROWS - 4))
        self.rapid.setCurrentIndex(len(RAPID_SELECT_CODES) - 1)
        self.rapid.currentIndexChanged.connect(
            lambda i: backend.panel_set_rapid_contacts(self.rapid.itemData(i)))
        grid.addWidget(caption("Rapid P05"), 3, 0)
        grid.addWidget(self.rapid, 3, 1)
        sec.body.addLayout(grid)

        btns = QHBoxLayout()
        self.btn_start = big_button("Cycle Start", "status_ok")
        self.btn_pause = big_button("Cycle Pause", "btn_danger")
        # pressed/released so a held button can be simulated with the mouse
        self.btn_start.pressed.connect(lambda: backend.panel_buttons(start=True))
        self.btn_start.released.connect(lambda: backend.panel_buttons(start=False))
        self.btn_pause.pressed.connect(lambda: backend.panel_buttons(pause=True))
        self.btn_pause.released.connect(lambda: backend.panel_buttons(pause=False))
        btns.addWidget(self.btn_start)
        btns.addWidget(self.btn_pause)
        sec.body.addLayout(btns)
        root.addWidget(sec)

        inj = Section("Fault injection (offline)")
        self.chk = {}
        for key, text in (("I09", "I09 E-stop chain open"), ("I14", "I14 VFD fault"),
                          ("I14m", "I14 missing"), ("stale", "Stale machine data"),
                          ("link", "Disconnect link"), ("limX", "X limit switch made"),
                          ("limY", "Y limit switch made"), ("limZ", "Z limit switch made"),
                          ("I12", "Work probe installed"),
                          ("I13", "Tool setter installed")):
            c = QCheckBox(text)
            c.setStyleSheet(f"color: {COLORS['text_primary']};")
            c.toggled.connect(lambda on, k=key: self._inject(k, on))
            inj.body.addWidget(c)
            self.chk[key] = c
        b = big_button("Next command times out")
        b.clicked.connect(backend.inject_command_timeout)
        inj.body.addWidget(b)
        root.addWidget(inj)
        root.addStretch(1)

    def release_buttons(self) -> None:
        """Let go of a held on-screen Start/Pause. Called when the window loses
        activation or the panel hides: a mouse release that never arrives
        must not leave a button held."""
        for b in (self.btn_start, self.btn_pause):
            b.setDown(False)
        self.backend.panel_buttons(start=False, pause=False)

    def hideEvent(self, e) -> None:          # noqa: N802 (Qt override)
        self.release_buttons()
        super().hideEvent(e)

    def _pot(self, setter, initial: float):
        s = QSlider(Qt.Horizontal)
        s.setRange(0, 1000)
        s.setToolTip("Center = mechanical 100 % detent")
        s.setValue(int(round(initial * 1000)))
        nosig = QCheckBox("no signal")
        nosig.setStyleSheet(f"color: {COLORS['text_secondary']};")

        def apply():
            setter(None if nosig.isChecked() else s.value() / 1000.0)
        s.valueChanged.connect(lambda _v: apply())
        nosig.toggled.connect(lambda _c: apply())
        return s, nosig

    def _inject(self, key: str, on: bool) -> None:
        b = self.backend
        if key == "I09":
            b.set_status("I09", StatusInput(True, True, not on))
        elif key == "I14":
            b.set_status("I14", StatusInput(True, True, not on))
        elif key == "I14m":
            b.set_status("I14", StatusInput(not on, not on, None if on else True))
        elif key == "stale":
            b.inject_stale(on)
        elif key == "link":
            b.disconnect() if on else b.reconnect()
        elif key.startswith("lim"):
            b.inject_limit("XYZ".index(key[3]), on)
        elif key in ("I12", "I13"):
            b.set_probe(key, ProbeInput(present=on))
            if key == "I12" and b.sim_surface_z is None:
                b.sim_surface_z = SIM_PART_TOP_Z     # a part for the probe to find
