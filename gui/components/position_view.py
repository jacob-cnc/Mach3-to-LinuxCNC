"""Manual tab position viewer: where the spindle is in the work envelope.

Adapted from the lathe's gui/components/position_graph.py (Industry CAM
Engine): a bright dot for the tool, a trail of recent positions and a dashed
travel envelope. Mill changes (plan doc "Mill GUI plan", 2026-12-16): no
diameter or radius handling, a plane selector (XY, XZ, YZ) like the Run tab
preview, the envelope from the controller INI soft limits, and a marker at
the active work zero. Plus a fixed isometric 3D view
(gui/components/views.py; Jacob, 2026-12-16).

Read-only. It draws snapshots and never sends a command. Positions are
machine coordinates (inches internally, display units on screen), so the
envelope and the work zero marker share one frame.
"""

from __future__ import annotations

from collections import deque
from math import isfinite
from typing import Callable, Optional

import pyqtgraph as pg
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from gui.colors import COLORS, FONTS
from gui.components.hover_readout import attach_hover
from gui.components.views import (
    ISO, PLANES, VIEWS, add_triad, bounds, box_corners, box_edges, project, project_all,
    set_view_axes,
)
from gui.unit_state import UnitState
from machine.interface import Freshness, MachineSnapshot

TRAIL_MAX_POINTS = 600            # 30 s of history at the 50 ms poll
TRAIL_MIN_STEP_IN = 0.0002        # skip points closer than this to the last one


class PositionView(QWidget):
    """2D live position plot with a plane selector.

    ``limits`` returns ((min, max) for X, Y, Z) in machine inches, or an
    empty value when the travel is unknown (no envelope is drawn then).
    """

    def __init__(self, units: UnitState, limits: Callable[[], tuple] = lambda: (),
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.units = units
        self._limits = limits
        self._trail: deque = deque(maxlen=TRAIL_MAX_POINTS)
        self._pos: Optional[tuple] = None          # machine inches
        self._work_zero: Optional[tuple] = None    # machine inches
        self._fitted = False
        self._homed: Optional[bool] = None
        self._overlay: list = []          # compound jog path, machine inches

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        row = QHBoxLayout()
        row.addWidget(QLabel("Plane"))
        self.plane = QComboBox()
        self.plane.addItems(list(VIEWS))
        self.plane.setToolTip("Viewing plane, or a fixed isometric 3D view. Changes the view only.")
        self.plane.currentIndexChanged.connect(lambda _i: self.redraw(refit=True))
        row.addWidget(self.plane)
        self.btn_fit = QPushButton("Fit envelope")
        self.btn_fit.setToolTip("Show the whole travel envelope (or double-click the plot)")
        self.btn_fit.clicked.connect(self.fit)
        row.addWidget(self.btn_fit)
        self.btn_clear = QPushButton("Clear trail")
        self.btn_clear.setToolTip("Forget the recent-motion trail")
        self.btn_clear.clicked.connect(self.clear_trail)
        row.addWidget(self.btn_clear)
        for b in (self.btn_fit, self.btn_clear):        # Jacob: M55/M56 at half size
            b.setStyleSheet("QPushButton { font-size: 9pt; padding: 2px 6px; min-height: 0px; }")
            b.setFixedSize(b.sizeHint().width(), 30)
        row.addStretch(1)
        lay.addLayout(row)

        self.plot = pg.PlotWidget(background=COLORS["graph_bg"])
        self.plot.showGrid(x=True, y=True, alpha=0.25)
        self.plot.setAspectLocked(True)
        self.plot.setMenuEnabled(False)
        self.plot.hideButtons()
        self.plot.scene().sigMouseClicked.connect(self._on_click)
        attach_hover(self.plot, self._hover_text)
        # Keep the envelope framed as the section resizes, until the operator
        # pans or zooms by hand; Fit envelope (or double-click) re-arms it.
        self.auto_fit = True
        self.plot.getViewBox().sigRangeChangedManually.connect(self._manual_range)
        lay.addWidget(self.plot, 1)

        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setStyleSheet(
            f"color: {COLORS['text_subtle']}; font-size: {FONTS['small_size']}pt;")
        lay.addWidget(self.note)

        self._env_item = self._trail_item = self._dot_item = self._zero_item = None
        units.changed.connect(lambda _u: self.redraw(refit=True))
        self.redraw(refit=True)

    # ------------------------------------------------------------ helpers
    def _view(self) -> str:
        return self.plane.currentText()

    def _axes(self) -> tuple:
        """Plane axes; the isometric view has none (XY stands in)."""
        return PLANES.get(self._view(), (0, 1))

    def limits3(self) -> Optional[tuple]:
        """((min, max) for X, Y, Z) in inches, or None when unknown or invalid."""
        try:
            lim = tuple(self._limits() or ())
        except Exception:  # noqa: BLE001 - an unreadable INI only hides the box
            lim = ()
        if len(lim) != 3:
            return None
        try:
            box = tuple((float(lo), float(hi)) for lo, hi in lim)
        except (TypeError, ValueError):
            return None
        if not all(isfinite(v) for pair in box for v in pair) or any(lo > hi for lo, hi in box):
            return None
        return box

    def envelope(self) -> Optional[tuple]:
        """((amin, amax), (bmin, bmax)) of the current plane in inches."""
        box = self.limits3()
        if box is None:
            return None
        a, b = self._axes()
        return box[a], box[b]

    def trail_points(self) -> list:
        return list(self._trail)

    # ------------------------------------------------------------ drawing
    def redraw(self, refit: bool = False) -> None:
        self.plot.clear()
        self._env_item = self._trail_item = self._dot_item = self._zero_item = None
        self._triad = []
        view = self._view()
        a, b = self._axes()
        k = self.units.to_display(1.0)
        u = self.units.suffix
        set_view_axes(self.plot, view, f"{'XYZ'[a]} machine ({u})", f"{'XYZ'[b]} machine ({u})")
        box = self.limits3()
        if box:
            self._env_item = self.plot.plot(
                *box_edges(view, box, k), connect="finite",
                pen=pg.mkPen(COLORS["graph_stock"], width=1, style=Qt.DashLine))
            if view == ISO:
                span = max(hi - lo for lo, hi in box) or 1.0
                self._triad = add_triad(self.plot, tuple(lo for lo, _ in box),
                                        max(span * 0.12, 0.5), k)
        self._overlay_item = self.plot.plot(
            [], [], pen=pg.mkPen(COLORS["graph_rapid"], width=2, style=Qt.DashDotLine))
        self._trail_item = self.plot.plot(
            [], [], pen=pg.mkPen(COLORS["graph_feed"], width=2))
        self._zero_item = pg.ScatterPlotItem(
            [], [], size=14, symbol="+", pen=pg.mkPen(COLORS["graph_arc"], width=2),
            brush=None)
        self.plot.addItem(self._zero_item)
        self._drop_item = self.plot.plot(
            [], [], pen=pg.mkPen(COLORS["graph_crosshair"], width=1, style=Qt.DotLine))
        self._dot_item = pg.ScatterPlotItem(
            [], [], size=12, brush=pg.mkBrush(COLORS["graph_tool_dot"]),
            pen=pg.mkPen(COLORS["text_primary"]))
        self.plot.addItem(self._dot_item)
        self._draw_dynamic()
        if refit or not self._fitted:
            self.fit()

    def set_overlay(self, points: list) -> None:
        """Compound jog path (3D machine-inch points); [] hides it."""
        points = list(points)
        if points == self._overlay:
            return
        self._overlay = points
        self._draw_dynamic()

    def _draw_dynamic(self) -> None:
        view = self._view()
        k = self.units.to_display(1.0)
        if getattr(self, "_overlay_item", None) is not None:
            self._overlay_item.setData(*project_all(view, self._overlay, k))
        if self._trail_item is not None:
            pts = self._trail
            self._trail_item.setData(*project_all(view, pts, k) if len(pts) > 1 else ([], []))
        if self._dot_item is not None:
            self._dot_item.setData(*project_all(view, [self._pos] if self._pos else [], k))
        if self._zero_item is not None:
            self._zero_item.setData(
                *project_all(view, [self._work_zero] if self._work_zero else [], k))
        if getattr(self, "_drop_item", None) is not None:
            # Isometric depth cue: a dotted drop line from the spindle to the
            # table (Z minimum), so height reads at a glance.
            box = self.limits3()
            if view == ISO and self._pos is not None and box:
                floor = (self._pos[0], self._pos[1], box[2][0])
                self._drop_item.setData(*project_all(view, [self._pos, floor], k))
            else:
                self._drop_item.setData([], [])

    def fit(self) -> None:
        """Frame the envelope, or the tool when the travel is unknown."""
        k = self.units.to_display(1.0)
        box = self.limits3()
        vb = self.plot.getViewBox()
        view = self._view()
        if box:
            (u0, u1), (v0, v1) = bounds(view, box_corners(box), k)
            vb.setRange(xRange=(u0, u1), yRange=(v0, v1), padding=0.04)
            self._fitted = True
            self.auto_fit = True
        elif self._pos is not None:
            pu, pv = project(view, self._pos)
            span = 1.0 * k
            vb.setRange(xRange=(pu * k - span, pu * k + span),
                        yRange=(pv * k - span, pv * k + span))
            self._fitted = True

    def _hover_text(self, x: float, y: float) -> str:
        if self._view() == ISO:
            return ""          # a screen point is a line in 3D: no single coordinate
        a, b = self._axes()
        n = 3 if self.units.is_metric else 4
        return f"{'XYZ'[a]} {x:.{n}f}  {'XYZ'[b]} {y:.{n}f} {self.units.suffix}"

    def _manual_range(self, *_args) -> None:
        self.auto_fit = False

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.auto_fit:
            self.fit()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self.auto_fit:
            self.fit()

    def clear_trail(self) -> None:
        self._trail.clear()
        self._draw_dynamic()

    def _on_click(self, event) -> None:
        if event.double():
            self.fit()

    # ------------------------------------------------------------ snapshot
    def update_snapshot(self, s: MachineSnapshot) -> None:
        current = s.connected and s.freshness is Freshness.FRESH
        pos = tuple(a.machine_in for a in s.axes)
        valid = current and len(pos) == 3 and all(
            isinstance(v, (int, float)) and isfinite(v) for v in pos)
        if not valid:
            self._pos = None
            self._work_zero = None
            self.note.setText("No current position: the dot and work zero are hidden until "
                              "fresh machine data arrives.")
            self._draw_dynamic()
            return
        homed = s.all_homed
        if self._homed is not None and homed != self._homed:
            self._trail.clear()        # homing moves the frame: old points mislead
        self._homed = homed
        self._pos = pos
        zero = None
        if all(isfinite(a.machine_in - a.work_in) for a in s.axes):
            zero = tuple(a.machine_in - a.work_in for a in s.axes)
        self._work_zero = zero
        last = self._trail[-1] if self._trail else None
        if last is None or max(abs(p - q) for p, q in zip(pos, last)) > TRAIL_MIN_STEP_IN:
            self._trail.append(pos)
        if not s.all_homed:
            self.note.setText("Not homed: machine position is relative to where the "
                              "controller started, so the envelope is only a guide.")
        elif self.envelope() is None:
            self.note.setText("Travel limits unknown: no envelope shown.")
        else:
            self.note.setText(f"Dot: spindle. + : {s.active_wcs} work zero. "
                              "Dashed box: soft limits. Double-click to fit.")
        if not self._fitted:
            self.fit()
        self._draw_dynamic()


def travel_limits_in(backend) -> tuple:
    """Soft limits in machine inches: the controller INI when attached, the
    mock's own travel offline, else () (unknown: no envelope)."""
    from machine.interface import OperatingMode  # noqa: PLC0415

    ini = backend.controller_files()
    if ini is not None:
        if getattr(ini, "linear_units", "") not in ("inch", "in"):
            return ()          # never draw a metric INI box on an inch plot
        return tuple(getattr(ini, "limits", ()) or ())
    if backend.mode is OperatingMode.OFFLINE:
        from machine import constants as C  # noqa: PLC0415
        return C.TRAVEL_IN
    return ()


def position_section(units: UnitState, backend):
    """The Manual tab's collapsible "Position" section and its viewer."""
    from gui.components.widgets import Section  # noqa: PLC0415

    sec = Section("Position (machine coordinates, view only)", collapsible=True)
    view = PositionView(units, lambda: travel_limits_in(backend))
    sec.body.addWidget(view, 1)
    return sec, view
