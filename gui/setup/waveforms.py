"""Diagnostics: following-error and position waveforms (PID viewer, Phase A).

Read-only. Adapted from the lathe's tuning tab (Industry CAM Engine
gui/commissioning/tuning_graph.py, tuning_provider.py, ini_io.py): a
scrolling following-error chart with FERROR / MIN_FERROR lines, freeze and
peak hold, the commanded and feedback positions of one axis, and the INI
gains for reference. Mill changes: three axes (X, Y, Z), pyqtgraph instead of
QPainter (the mill already uses it), no spindle encoder, no radius handling,
and NO gain editing. Phase B (Apply Live, Save to INI, behind commissioning
mode) waits for Codex's pid + velocity-mode stepgen HAL template at M3.

Data comes from the same snapshot every page gets, so it is sampled at the
GUI poll rate (about 20 Hz) from LinuxCNC joint status and the mill-gui
position pins. It shows trends, not servo-thread detail: use halscope for
that. Offline, the mock has no servo loop, so a clearly labelled synthetic
error derived from the mock's axis velocity stands in.
"""

from __future__ import annotations

import configparser
from collections import deque
from math import isfinite, nan, sin
from pathlib import Path
import random
from typing import Optional

import pyqtgraph as pg
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from gui.colors import COLORS
from gui.components.hover_readout import attach_hover
from gui.components.widgets import Section, caption
from gui.unit_state import UnitState
from machine.interface import Freshness, MachineSnapshot, OperatingMode

AXES = "XYZ"
AXIS_COLORS = (COLORS["status_info"], COLORS["status_ok"], "#D4A840")   # X blue, Y green, Z amber
WINDOWS_S = (5, 10, 30, 60)
MAX_SAMPLES = 60 * 25               # 60 s at the 50 ms poll, with headroom
GAIN_KEYS = ("P", "I", "D", "FF0", "FF1", "FF2", "BIAS", "DEADBAND", "MAX_OUTPUT",
             "MAX_ERROR", "FERROR", "MIN_FERROR")
LIVE_CANDIDATE_INI = Path(__file__).resolve().parents[2] / "config/live/industry-mill-live.ini"
# Position traces of the selected axis: (label, pin suffix or None for status).
POSITION_TRACES = (
    ("Commanded (pos-cmd)", "pos-cmd", COLORS["text_primary"]),
    ("Stepgen feedback (pos-fb)", "pos-fb", COLORS["status_ok"]),
    ("Pulse estimate", "pulse-estimate", COLORS["graph_rapid"]),
)


def read_joint_gains(ini_path) -> dict:
    """{joint index: {KEY: text}} for JOINT_0..2, values as written ('TBD' kept).
    Missing file or section reads as {}; never raises."""
    cp = configparser.ConfigParser(strict=False, interpolation=None,
                                   inline_comment_prefixes=("#", ";"))
    cp.optionxform = str.upper
    try:
        if not ini_path or not cp.read(str(ini_path), encoding="utf8"):
            return {}
    except (configparser.Error, OSError, UnicodeError):
        return {}
    out = {}
    for j in range(3):
        sec = f"JOINT_{j}"
        if cp.has_section(sec):
            out[j] = {k: cp.get(sec, k).strip() for k in GAIN_KEYS if cp.has_option(sec, k)}
    return out


def ferror_limits(gains: dict, joint: int) -> tuple:
    """(FERROR, MIN_FERROR) as floats, None where missing or not a number."""
    row = gains.get(joint, {})
    vals = []
    for key in ("FERROR", "MIN_FERROR"):
        try:
            v = float(row.get(key, ""))
            vals.append(v if isfinite(v) and v > 0 else None)
        except ValueError:
            vals.append(None)
    return tuple(vals)


class TraceBuffer:
    """Time-stamped samples of named channels. A NaN sample breaks the line."""

    def __init__(self, maxlen: int = MAX_SAMPLES) -> None:
        self.t: deque = deque(maxlen=maxlen)
        self.ch: dict = {}
        self._maxlen = maxlen

    def add(self, t: float, values: dict) -> None:
        self.t.append(t)
        for name in set(self.ch) | set(values):
            if name not in self.ch:
                self.ch[name] = deque([nan] * (len(self.t) - 1), maxlen=self._maxlen)
            v = values.get(name)
            self.ch[name].append(float(v) if isinstance(v, (int, float)) and isfinite(v) else nan)

    def gap(self, t: float) -> None:
        """Record an interval with no usable data so lines do not bridge it."""
        if self.t and all(not isfinite(d[-1]) for d in self.ch.values()):
            return
        self.add(t, {})

    def clear(self) -> None:
        self.t.clear()
        self.ch.clear()

    def window(self, name: str, seconds: float, now: Optional[float] = None) -> tuple:
        """(times relative to now, values) for the last ``seconds``."""
        if not self.t or name not in self.ch:
            return [], []
        now = self.t[-1] if now is None else now
        ts, vs = [], []
        for t, v in zip(self.t, self.ch[name]):
            if now - t <= seconds:
                ts.append(t - now)
                vs.append(v)
        return ts, vs

    def peak(self, name: str, seconds: float) -> Optional[float]:
        _, vs = self.window(name, seconds)
        finite = [abs(v) for v in vs if isfinite(v)]
        return max(finite) if finite else None


class SyntheticServo:
    """Offline stand-in for a closed loop: error that grows with velocity and
    acceleration plus small noise. Never shown as a measurement."""

    LAG_S = 0.004
    NOISE_IN = 0.00004

    def __init__(self, seed: int = 3040) -> None:
        self._rng = random.Random(seed)
        self._v = [0.0, 0.0, 0.0]

    def error(self, axis: int, velocity_in_s: float, t: float) -> float:
        accel = velocity_in_s - self._v[axis]
        self._v[axis] = velocity_in_s
        ripple = 0.00003 * sin(t * 9.0 + axis) if abs(velocity_in_s) > 1e-6 else 0.0
        return (velocity_in_s * self.LAG_S + accel * 0.002 + ripple
                + self._rng.gauss(0.0, self.NOISE_IN))


class WaveformPanel(QWidget):
    """Following error of X, Y and Z plus one axis's positions, read-only."""

    def __init__(self, units: Optional[UnitState] = None, backend=None,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.units = units or UnitState()
        self.backend = backend
        self.buffer = TraceBuffer()
        self.synthetic = SyntheticServo()
        self.frozen = False
        self.source = ""
        self._last_seq = None
        self._gains: dict = {}
        self._gains_from = None

        root = QHBoxLayout(self)
        left = QVBoxLayout()
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Axis"))
        self.axis = QComboBox()
        self.axis.addItems(list(AXES))
        self.axis.setToolTip("Axis for the position chart and the FERROR lines")
        self.axis.currentIndexChanged.connect(lambda _i: self._redraw_all())
        controls.addWidget(self.axis)
        controls.addWidget(QLabel("Window"))
        self.window = QComboBox()
        for s in WINDOWS_S:
            self.window.addItem(f"{s} s", s)
        self.window.setCurrentIndex(1)
        self.window.currentIndexChanged.connect(lambda _i: self.refresh())
        controls.addWidget(self.window)
        self.btn_freeze = QPushButton("Freeze")
        self.btn_freeze.setCheckable(True)
        self.btn_freeze.setToolTip("Hold the picture. Samples keep being recorded.")
        self.btn_freeze.toggled.connect(self.set_frozen)
        controls.addWidget(self.btn_freeze)
        self.btn_clear = QPushButton("Clear")
        self.btn_clear.setToolTip("Forget recorded samples and peaks (display only)")
        self.btn_clear.clicked.connect(self.clear)
        controls.addWidget(self.btn_clear)
        controls.addStretch(1)
        left.addLayout(controls)
        self.source_note = caption("")
        self.source_note.setWordWrap(True)
        left.addWidget(self.source_note)

        sec_err = Section("Following error (commanded minus actual)")
        self.err_plot = pg.PlotWidget(background=COLORS["graph_bg"])
        self.err_plot.showGrid(x=True, y=True, alpha=0.25)
        self.err_plot.setMenuEnabled(False)
        self.err_plot.addLegend(offset=(8, 8))
        self.err_curves = [self.err_plot.plot([], [], name=a, connect="finite",
                                              pen=pg.mkPen(c, width=2))
                           for a, c in zip(AXES, AXIS_COLORS)]
        limit_pen = pg.mkPen(COLORS["status_warning"], width=1, style=Qt.DashLine)
        min_pen = pg.mkPen(COLORS["graph_stock"], width=1, style=Qt.DotLine)
        self.ferror_lines = [pg.InfiniteLine(angle=0, pen=limit_pen) for _ in range(2)]
        self.min_lines = [pg.InfiniteLine(angle=0, pen=min_pen) for _ in range(2)]
        for line in (*self.ferror_lines, *self.min_lines):
            self.err_plot.addItem(line, ignoreBounds=True)
        attach_hover(self.err_plot, lambda t, v: (
            f"t {t:+.2f} s  error {v:+.{4 if self.units.is_metric else 5}f} {self.units.suffix}"))
        sec_err.body.addWidget(self.err_plot, 1)
        self.peaks = caption("")
        self.peaks.setWordWrap(True)
        self.peaks.setToolTip("Window peak: largest |error| in the visible window. "
                              "Controller peak: LinuxCNC's ferror high mark.")
        sec_err.body.addWidget(self.peaks)
        left.addWidget(sec_err, 3)

        sec_pos = Section("Position of the selected axis")
        self.pos_plot = pg.PlotWidget(background=COLORS["graph_bg"])
        self.pos_plot.showGrid(x=True, y=True, alpha=0.25)
        self.pos_plot.setMenuEnabled(False)
        self.pos_plot.addLegend(offset=(8, 8))
        self.pos_curves = {suffix: self.pos_plot.plot([], [], name=label, connect="finite",
                                                      pen=pg.mkPen(color, width=2))
                           for label, suffix, color in POSITION_TRACES}
        self.pos_curves["status"] = self.pos_plot.plot(
            [], [], name="Machine position (status)", connect="finite",
            pen=pg.mkPen(COLORS["graph_arc"], width=2, style=Qt.DashLine))
        attach_hover(self.pos_plot, lambda t, v: (
            f"t {t:+.2f} s  {AXES[self.axis.currentIndex()]} "
            f"{v:.{3 if self.units.is_metric else 4}f} {self.units.suffix}"))
        sec_pos.body.addWidget(self.pos_plot, 1)
        self.pos_note = caption("Pins are motor coordinates (home offset included): compare "
                                "them with each other, not with the DRO.")
        self.pos_note.setWordWrap(True)
        sec_pos.body.addWidget(self.pos_note)
        left.addWidget(sec_pos, 2)
        root.addLayout(left, 3)

        sec_gains = Section("PID gains from the INI (read-only)")
        self.gain_source = caption("")
        self.gain_source.setWordWrap(True)
        sec_gains.body.addWidget(self.gain_source)
        self.gains = QTableWidget(len(GAIN_KEYS), 3)
        self.gains.setHorizontalHeaderLabels([f"Joint {j} ({a})" for j, a in enumerate(AXES)])
        self.gains.setVerticalHeaderLabels(list(GAIN_KEYS))
        self.gains.setEditTriggers(QTableWidget.NoEditTriggers)
        self.gains.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r in range(len(GAIN_KEYS)):
            for c in range(3):
                self.gains.setItem(r, c, QTableWidgetItem("--"))
        sec_gains.body.addWidget(self.gains, 1)
        phase_b = caption(
            "View only. Nothing on this page changes gains or sends commands. Live gain "
            "edits (Apply Live, Save to INI) come at M3 commissioning, once the scale "
            "feedback HAL uses pid with stepgen velocity mode.")
        phase_b.setWordWrap(True)
        sec_gains.body.addWidget(phase_b)
        root.addWidget(sec_gains, 2)

        self.units.changed.connect(lambda _u: self._redraw_all())
        self._load_gains()
        self._redraw_all()

    # ---------------------------------------------------------------- gains
    def _ini_path(self):
        ini = self.backend.controller_files() if self.backend is not None else None
        if ini is not None and getattr(ini, "ini_path", ""):
            return ini.ini_path, "Controller INI"
        if LIVE_CANDIDATE_INI.is_file():
            return LIVE_CANDIDATE_INI, "Repo live candidate (not attached; for reference)"
        return None, "No INI available"

    def _load_gains(self) -> None:
        path, label = self._ini_path()
        if path == self._gains_from:
            return
        self._gains_from = path
        self._gains = read_joint_gains(path) if path else {}
        self.gain_source.setText(f"{label}: {Path(path).name}" if path else label)
        for r, key in enumerate(GAIN_KEYS):
            for j in range(3):
                text = self._gains.get(j, {}).get(key, "--") or "--"
                if self.gains.item(r, j).text() != text:
                    self.gains.item(r, j).setText(text)
        self._place_limits()

    def _place_limits(self) -> None:
        ferror, min_ferror = ferror_limits(self._gains, self.axis.currentIndex())
        k = self.units.to_display(1.0)
        for lines, v in ((self.ferror_lines, ferror), (self.min_lines, min_ferror)):
            for line, sign in zip(lines, (1, -1)):
                line.setVisible(v is not None)
                if v is not None:
                    line.setValue(sign * v * k)

    # ------------------------------------------------------------- controls
    def set_frozen(self, frozen: bool) -> None:
        self.frozen = bool(frozen)
        if self.btn_freeze.isChecked() != self.frozen:
            self.btn_freeze.setChecked(self.frozen)
        self.btn_freeze.setText("Resume" if self.frozen else "Freeze")
        if not self.frozen:
            self.refresh()

    def clear(self) -> None:
        self.buffer.clear()
        self.refresh(force=True)

    def _redraw_all(self) -> None:
        u = self.units.suffix
        self.err_plot.setLabel("left", f"Error ({u})")
        self.err_plot.setLabel("bottom", "Time (s)")
        a = AXES[self.axis.currentIndex()]
        self.pos_plot.setLabel("left", f"{a} ({u})")
        self.pos_plot.setLabel("bottom", "Time (s)")
        self._place_limits()
        self.refresh(force=True)

    # ------------------------------------------------------------- snapshot
    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._load_gains()
        usable = s.connected and s.freshness is Freshness.FRESH
        if not usable:
            self.buffer.gap(s.timestamp)
            self.source = "No fresh machine data: the charts pause with a gap."
            self._last_seq = None
            self.refresh()
            return
        if s.sequence == self._last_seq:
            return
        self._last_seq = s.sequence
        values = {}
        offline = s.mode is OperatingMode.OFFLINE
        for i, axis in enumerate(s.axes[:3]):
            a = AXES[i].lower()
            if offline:
                values[f"{a}-ferr"] = self.synthetic.error(i, axis.velocity_in_s, s.timestamp)
            else:
                values[f"{a}-ferr"] = axis.following_error_in
            values[f"{a}-status"] = axis.machine_in
        pins = {p.name: p.value for p in s.hal_pins if p.bound}
        for a in "xyz":
            for _, suffix, _ in POSITION_TRACES:
                values[f"{a}-{suffix}"] = pins.get(f"{a}-{suffix}")
        self.buffer.add(s.timestamp, values)
        self._controller_peaks = [ax.following_peak_in for ax in s.axes[:3]]
        if offline:
            self.source = ("SYNTHETIC following error: the offline mock has no servo loop. "
                           "Shape only, not a measurement.")
        else:
            self.source = ("LinuxCNC joint status, sampled at the GUI poll (about 20 Hz). "
                           "Trends only: use halscope for servo-rate detail.")
        self.refresh()

    def refresh(self, force: bool = False) -> None:
        self.source_note.setText(self.source)
        if self.frozen and not force:
            return
        if not force and not self.isVisible():
            return
        seconds = self.window.currentData() or WINDOWS_S[1]
        k = self.units.to_display(1.0)
        for a, curve in zip("xyz", self.err_curves):
            ts, vs = self.buffer.window(f"{a}-ferr", seconds)
            curve.setData(ts, [v * k for v in vs])
        self.err_plot.setXRange(-seconds, 0, padding=0)
        a = "xyz"[self.axis.currentIndex()]
        any_pin = False
        for suffix, curve in self.pos_curves.items():
            ts, vs = self.buffer.window(f"{a}-{suffix}", seconds)
            if suffix != "status" and any(isfinite(v) for v in vs):
                any_pin = True
            curve.setData(ts, [v * k for v in vs])
        self.pos_plot.setXRange(-seconds, 0, padding=0)
        self.pos_note.setText(
            "Pins are motor coordinates (home offset included): compare them with each "
            "other, not with the DRO." if any_pin else
            "No position pins in this mode: showing the status machine position only.")
        peaks = getattr(self, "_controller_peaks", (None, None, None))
        parts = []
        for i, axis in enumerate(AXES):
            now = self.buffer.window(f"{axis.lower()}-ferr", seconds)[1]
            cur = next((v for v in reversed(now) if isfinite(v)), None)
            wpk = self.buffer.peak(f"{axis.lower()}-ferr", seconds)
            ctl = peaks[i] if i < len(peaks) else None
            fmt = (lambda v: "--" if v is None else f"{v * k:+.5f}" if not self.units.is_metric
                   else f"{v * k:+.4f}")
            parts.append(f"{axis}  now {fmt(cur)}  window peak "
                         f"{'--' if wpk is None else fmt(wpk).lstrip('+')}  controller peak "
                         f"{'--' if ctl is None else fmt(ctl).lstrip('+')}")
        self.peaks.setText(f"({self.units.suffix})   " + "     ".join(parts))
