"""Manual tab: compound jog section (one wheel drives two axes).

Adapted from the lathe's compound slide (Industry CAM Engine Manual tab:
linear angle and quarter-arc modes, quadrant graphic). Mill changes: the
plane is selectable (XY, XZ, YZ), the drive wheel is either wheel of that
plane, and a "globe" dial shows and sets the direction (linear) or the
quarter (arc) in the plane as the position viewer draws it (A right, B up).

The section only sends route requests and cumulative counts through the
backend (machine/compound.py CompoundJog). It never commands moves directly:
motion still comes from the wheel, through the jog scale on knob P06.
Incremental jog mode, homed axes and a valid knob throw are required, and any
interlock ends the session and hands both axes back to their own wheels.
"""

from __future__ import annotations

import math
from typing import Callable, Optional

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (
    QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QWidget,
)

from gui.colors import COLORS
from gui.components.widgets import Section, caption
from gui.unit_state import UnitState
from machine.compound import (
    AXIS_NAMES, LINEAR_PRESETS, PLANE_AXES, ArcStart, CompoundJog, Quadrant, arc_geometry,
    compound_block_reason, max_throw_for, normalise_angle,
)

CAPTION_H = 18        # one caption row under the dial
QUADRANTS = (Quadrant.NE, Quadrant.NW, Quadrant.SW, Quadrant.SE)


class DirectionDial(QWidget):
    """Globe-style selector: a circle in the plane, A to the right, B up.

    Linear: an arrow at the angle; click or drag to set it (snaps to 5 deg,
    Shift for 1 deg). Arc: four quarters; click one to choose it. The start
    end of the arc is marked with a dot; the arc spans 1-4 quarters from the
    chosen one, in the direction the start end implies.
    """

    angle_changed = pyqtSignal(float)
    quadrant_changed = pyqtSignal(object)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(150, 150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.mode = "linear"
        self.angle = 45.0
        self.quadrant = Quadrant.NE
        self.start = ArcStart.A_END
        self.quarters = 1
        self.labels = ("X", "Y")
        self.setToolTip("Click to set the direction (linear) or the quarter (arc)")

    def set_state(self, mode, angle, quadrant, start, labels, quarters: int = 1) -> None:
        self.mode, self.angle, self.quadrant, self.start = mode, angle, quadrant, start
        self.labels, self.quarters = labels, quarters
        self.update()

    def _geometry(self):
        side = min(self.width() - 64, self.height() - 2 * CAPTION_H - 14)
        c = QPointF(self.width() / 2, self.height() / 2)
        return c, max(side / 2, 10)

    def _angle_at(self, pos) -> float:
        c, _ = self._geometry()
        return math.degrees(math.atan2(-(pos.y() - c.y()), pos.x() - c.x()))

    def mousePressEvent(self, ev) -> None:
        self._pick(ev)

    def mouseMoveEvent(self, ev) -> None:
        if ev.buttons() & Qt.LeftButton and self.mode == "linear":
            self._pick(ev)

    def _pick(self, ev) -> None:
        a = self._angle_at(ev.pos())
        if self.mode == "linear":
            step = 1.0 if ev.modifiers() & Qt.ShiftModifier else 5.0
            self.angle = normalise_angle(round(a / step) * step)
            self.angle_changed.emit(self.angle)
        else:
            q = QUADRANTS[int((a % 360) // 90)]
            self.quadrant = q
            self.quadrant_changed.emit(q)
        self.update()

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c, r = self._geometry()
        p.fillRect(self.rect(), QColor(COLORS["graph_bg"]))
        grid = QPen(QColor(COLORS["graph_grid"]), 1)
        p.setPen(grid)
        p.drawEllipse(c, r, r)
        p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
        p.setPen(QColor(COLORS["text_subtle"]))
        a_lab, b_lab = self.labels
        p.drawText(QRectF(c.x() + r + 2, c.y() - 9, 26, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   f"+{a_lab}")
        p.drawText(QRectF(c.x() - 13, c.y() - r - 20, 26, 18), Qt.AlignCenter, f"+{b_lab}")
        accent = QColor(COLORS["graph_feed"])
        if self.mode == "linear":
            t = math.radians(self.angle)
            tip = QPointF(c.x() + r * math.cos(t), c.y() - r * math.sin(t))
            tail = QPointF(c.x() - r * 0.6 * math.cos(t), c.y() + r * 0.6 * math.sin(t))
            p.setPen(QPen(accent, 3))
            p.drawLine(tail, tip)
            head = []
            for d in (150, -150):
                h = t + math.radians(d)
                head.append(QPointF(tip.x() + 12 * math.cos(h), tip.y() - 12 * math.sin(h)))
            p.setBrush(accent)
            p.drawPolygon(QPolygonF([tip, *head]))
            p.setPen(QColor(COLORS["text_primary"]))
            p.drawText(QRectF(4, self.height() - 20, self.width() - 8, 18),
                       Qt.AlignCenter, f"{self.angle:+.1f}\u00b0 from +{a_lab}")
        else:
            sa, sb = self.quadrant.value
            theta0, direction = arc_geometry(self.quadrant, self.start)
            rect = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
            p.setPen(QPen(accent, 4))
            p.setBrush(Qt.NoBrush)
            span_deg = direction * 90 * self.quarters
            p.drawArc(rect, int(round(math.degrees(theta0))) * 16, span_deg * 16)
            # Arrowhead at the far end shows the travel direction.
            end = theta0 + math.radians(span_deg)
            tip = QPointF(c.x() + r * math.cos(end), c.y() - r * math.sin(end))
            tang = end + direction * math.pi / 2
            head = [QPointF(tip.x() + 11 * math.cos(tang + d), tip.y() - 11 * math.sin(tang + d))
                    for d in (math.radians(150), math.radians(-150))]
            p.setBrush(accent)
            p.drawPolygon(QPolygonF([tip, *head]))
            # Start end: on the A axis side or the B axis side of the quarter.
            if self.start is ArcStart.A_END:
                dot = QPointF(c.x() + sa * r, c.y())
            else:
                dot = QPointF(c.x(), c.y() - sb * r)
            p.setBrush(QColor(COLORS["graph_tool_dot"]))
            p.setPen(QPen(QColor(COLORS["text_primary"]), 1))
            p.drawEllipse(dot, 6, 6)
            p.setPen(QColor(COLORS["text_primary"]))
            # Two rows (Jacob 23:27Z): one row was cut off in the narrow dial.
            p.drawText(QRectF(4, self.height() - 2 * CAPTION_H - 2, self.width() - 8,
                              2 * CAPTION_H), Qt.AlignHCenter | Qt.AlignBottom,
                       f"{self.quadrant.name}, {self.quarters} quarter"
                       f"{'s' if self.quarters > 1 else ''}\n"
                       f"{'CCW' if direction > 0 else 'CW'}, dot = tool")
        p.end()


class CompoundSection(Section):
    """Collapsible Manual tab section driving machine.compound.CompoundJog."""

    message = pyqtSignal(str, str)

    def __init__(self, backend, units: UnitState, limits_fn: Callable[[], tuple],
                 overlay: Optional[Callable[[list], None]] = None,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__("Compound jog  (one wheel, two axes)", parent, collapsible=True)
        self.backend = backend
        self.units = units
        self.jog = CompoundJog(backend, limits_fn)
        self._overlay = overlay or (lambda _pts: None)
        self._snap = None

        top = QHBoxLayout()
        self.btn_on = QPushButton("Compound OFF")
        self.btn_on.setCheckable(True)
        self.btn_on.setMinimumHeight(40)
        self.btn_on.setToolTip("Route the drive wheel along the path. Needs Incremental "
                               "jog mode, all axes homed and a valid knob throw.")
        self.btn_on.clicked.connect(self._toggle)
        top.addWidget(self.btn_on, 1)
        self.status = caption("")
        self.status.setWordWrap(True)
        top.addWidget(self.status, 2)
        self.body.addLayout(top)
        # Operator prompt (Jacob 2026-12-16 22:44Z): the knob is above the
        # throws compound jog allows on this machine. Hidden otherwise.
        self.knob_flag = QLabel("")
        self.knob_flag.setObjectName("compound_knob_flag")
        self.knob_flag.setWordWrap(True)
        self.knob_flag.setStyleSheet(f"QLabel {{ background-color: {COLORS['status_warning']};"
                                     f" color: {COLORS['text_on_light']}; font-weight: bold; padding: 4px; }}")
        self.knob_flag.hide()
        self.body.addWidget(self.knob_flag)
        self._knob_flagged = False
        self._knob_watch = False       # a session just ended: the knob may be settling

        row = QHBoxLayout()
        grid = QGridLayout()
        grid.addWidget(QLabel("Plane"), 0, 0)
        self.plane = QComboBox()
        self.plane.addItems(list(PLANE_AXES))
        grid.addWidget(self.plane, 0, 1)
        grid.addWidget(QLabel("Wheel"), 1, 0)
        self.drive = QComboBox()
        grid.addWidget(self.drive, 1, 1)
        grid.addWidget(QLabel("Path"), 2, 0)
        self.mode = QComboBox()
        self.mode.addItem("Line at angle", "linear")
        self.mode.addItem("Arc", "arc")
        grid.addWidget(self.mode, 2, 1)
        self.lbl_angle = QLabel("Angle")
        grid.addWidget(self.lbl_angle, 3, 0)
        self.angle = QDoubleSpinBox()
        self.angle.setRange(-180.0, 180.0)
        self.angle.setDecimals(1)
        self.angle.setSingleStep(0.5)
        self.angle.setWrapping(True)
        self.angle.setSuffix(" \u00b0")
        self.angle.setValue(45.0)
        self.angle.setToolTip("Counter-clockwise from the plane's first axis")
        grid.addWidget(self.angle, 3, 1)
        self.presets = QComboBox()
        self.presets.addItem("Presets")
        for a in LINEAR_PRESETS:
            self.presets.addItem(f"{a:g}\u00b0", a)
        grid.addWidget(self.presets, 4, 1)
        self.lbl_radius = QLabel("Radius")
        grid.addWidget(self.lbl_radius, 5, 0)
        self.radius = QDoubleSpinBox()
        self.radius.setDecimals(4)
        self.radius.setSingleStep(0.01)
        grid.addWidget(self.radius, 5, 1)
        self.lbl_start = QLabel("Tool at")
        grid.addWidget(self.lbl_start, 6, 0)
        self.start = QComboBox()
        grid.addWidget(self.start, 6, 1)
        self.lbl_quarters = QLabel("Quarters")
        grid.addWidget(self.lbl_quarters, 7, 0)
        self.quarters = QComboBox()
        self.quarters.setObjectName("compound_quarters")
        for n, text in ((1, "1 (90\u00b0)"), (2, "2 (180\u00b0)"), (3, "3 (270\u00b0)"),
                        (4, "4 (full circle)")):
            self.quarters.addItem(text, n)
        self.quarters.setToolTip("How far the arc travels: 1 to 4 quarters, starting in the "
                                 "quarter picked on the dial")
        grid.addWidget(self.quarters, 7, 1)
        row.addLayout(grid, 1)
        self.dial = DirectionDial()
        row.addWidget(self.dial, 1)
        self.body.addLayout(row)
        self.travel = caption("")
        self.body.addWidget(self.travel)

        self.plane.currentIndexChanged.connect(self._settings_changed)
        self.drive.currentIndexChanged.connect(self._settings_changed)
        self.mode.currentIndexChanged.connect(self._settings_changed)
        self.angle.valueChanged.connect(self._settings_changed)
        self.radius.valueChanged.connect(self._settings_changed)
        self.start.currentIndexChanged.connect(self._settings_changed)
        self.quarters.currentIndexChanged.connect(self._settings_changed)
        self.presets.activated.connect(self._preset)
        self.dial.angle_changed.connect(self.angle.setValue)
        self.dial.quadrant_changed.connect(self._quadrant_picked)
        units.changed.connect(lambda _u: self._sync_units())
        self._quadrant = Quadrant.NE
        self._sync_units()
        self._relabel()                     # expanded by default (Jacob, 2026-12-16)

    # ----------------------------------------------------------- settings
    def _sync_units(self) -> None:
        k = self.units.to_display(1.0)
        inches = self.jog.settings.radius_in
        self.radius.blockSignals(True)
        self.radius.setRange(0.001 * k, 10.0 * k)
        self.radius.setDecimals(3 if self.units.is_metric else 4)
        self.radius.setSuffix(f" {self.units.suffix}")
        self.radius.setValue(inches * k)
        self.radius.blockSignals(False)

    def _relabel(self) -> None:
        a, b = PLANE_AXES[self.plane.currentText()]
        names = (AXIS_NAMES[a], AXIS_NAMES[b])
        for combo, items in ((self.drive, [f"{n} wheel (P0{i})" for n, i in zip(names, (a, b))]),
                             (self.start, [f"{n} end" for n in names])):
            idx = combo.currentIndex()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(items)
            combo.setCurrentIndex(max(idx, 0))
            combo.blockSignals(False)
        arc = self.mode.currentData() == "arc"
        for w in (self.lbl_angle, self.angle, self.presets):
            w.setVisible(not arc)
        for w in (self.lbl_radius, self.radius, self.lbl_start, self.start,
                  self.lbl_quarters, self.quarters):
            w.setVisible(arc)
        self.dial.set_state(self.mode.currentData(), self.angle.value(), self._quadrant,
                            ArcStart.A_END if self.start.currentIndex() <= 0 else ArcStart.B_END,
                            names, self.quarters.currentData() or 1)

    def _preset(self, index: int) -> None:
        value = self.presets.itemData(index)
        if value is not None:
            self.angle.setValue(value)
        self.presets.setCurrentIndex(0)

    def _quadrant_picked(self, q) -> None:
        self._quadrant = q
        self._settings_changed()

    def _settings_changed(self, *_args) -> None:
        self._relabel()
        cfg = self.jog.settings
        cfg.plane = self.plane.currentText()
        cfg.drive = max(self.drive.currentIndex(), 0)
        cfg.mode = self.mode.currentData()
        cfg.angle_deg = self.angle.value()
        cfg.radius_in = self.units.from_display(self.radius.value())
        cfg.quadrant = self._quadrant
        cfg.start = ArcStart.A_END if self.start.currentIndex() <= 0 else ArcStart.B_END
        cfg.quarters = self.quarters.currentData() or 1
        if self.jog.active and self._snap is not None:
            # New settings start a new path from where the tool is now.
            why = self.jog.activate(self._snap)
            if why:
                self.message.emit(f"Compound jog stopped: {why}", "warn")
        self._refresh()

    # ------------------------------------------------------------ on/off
    def _toggle(self, checked: bool) -> None:
        if checked:
            why = "no machine data" if self._snap is None else self.jog.activate(self._snap)
            if why and self._snap is not None and self._knob_high(self._snap) is not None:
                self._flag_knob(self._snap, engaging=True)
            elif why:
                self.message.emit(f"Compound jog refused: {why}", "warn")
        else:
            self.jog.deactivate("switched off")
        self._refresh()

    def _refresh(self) -> None:
        on = self.jog.active
        self.btn_on.blockSignals(True)
        self.btn_on.setChecked(on)
        self.btn_on.blockSignals(False)
        cfg = self.jog.settings
        a, b = cfg.axes
        if on:
            self.btn_on.setText("Compound ON")
            self.btn_on.setStyleSheet(f"QPushButton {{ background-color: {COLORS['status_ok']};"
                                      f" font-weight: bold; }}")
            wheel = AXIS_NAMES[cfg.drive_axis]
            self.status.setText(f"{wheel} wheel drives {AXIS_NAMES[a]}{AXIS_NAMES[b]}. "
                                f"The other {AXIS_NAMES[a]}/{AXIS_NAMES[b]} wheel is ignored.")
        else:
            self.btn_on.setText("Compound OFF")
            self.btn_on.setStyleSheet("")
            why = self.jog.reason
            self.status.setText(f"Off: {why}" if why else "Off. Each wheel jogs its own axis.")
        e = self.jog.engine
        if on and self.jog.state == "active":
            self.travel.setText(f"Path travel {self.units.length(e.distance, sign=False)}"
                                + (f"   ({e.suppressed} counts held at a soft limit)"
                                   if e.suppressed else ""))
            self._overlay(e.path_points())
        else:
            self.travel.setText("")
            self._overlay([])

    # ----------------------------------------------------------- snapshot
    def update_snapshot(self, s) -> None:
        self._snap = s
        was = self.jog.active
        self.jog.update(s)
        ended = was and not self.jog.active
        if ended:
            self.message.emit(f"Compound jog off: {self.jog.reason}", "warn")
        if not self.jog.active:
            why = (self.backend.compound_unavailable_reason()
                   or compound_block_reason(s, max_throw_for(self.backend)))
            # Knob too high alone keeps the button live, so pressing it flags
            # the operator to turn the knob down instead of doing nothing.
            knob_only = bool(why) and self._knob_high(s) is not None and not (
                self.backend.compound_unavailable_reason()
                or compound_block_reason(s, 4))
            self.btn_on.setEnabled(not why or knob_only)
            self.btn_on.setToolTip(why or "Route the drive wheel along the path")
        self._flag_knob(s, engaging=ended)
        self._refresh()

    def _knob_high(self, s) -> Optional[int]:
        """The knob throw when it is above what compound jog allows here."""
        detent = getattr(getattr(s, "panel", None), "knob_detent", None)
        return detent if detent is not None and detent > max_throw_for(self.backend) else None

    def _flag_knob(self, s, engaging: bool = False) -> None:
        """Operator prompt (Jacob 2026-12-16 22:44Z): compound jog was asked for,
        or was running, with the knob above throw 1-3 on the real machine. The
        flag stays up until the knob is turned down."""
        detent = self._knob_high(s)
        engaging = engaging or self._knob_watch
        if detent is None:
            self._knob_flagged = False
            if getattr(s.panel, "knob_detent", None) is not None:
                self._knob_watch = False        # knob settled on an allowed throw
            elif engaging:
                self._knob_watch = True         # mid-turn: decide once it settles
        elif engaging and not self._knob_flagged:
            self._knob_watch = False
            limit = max_throw_for(self.backend)
            self.knob_flag.setText(f"Turn the jog knob down to throw 1-{limit}. Compound jog "
                                   f"does not run on throw {detent} on this machine.")
            self.message.emit(f"Compound jog: turn the jog knob to throw 1-{limit} "
                              f"(now on {detent})", "warn")
            self._knob_flagged = True
        self.knob_flag.setVisible(self._knob_flagged)
