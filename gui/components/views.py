"""View projections shared by the position viewer and the toolpath previews.

Three flat planes (XY, XZ, YZ) and a fixed isometric 3D view (Jacob,
2026-12-16). The isometric view is a plain 2D projection drawn by pyqtgraph:
no OpenGL, no new dependency (the lathe lock has no PyOpenGL and the target
PC's graphics driver is unknown), so it cannot be rotated. It looks from the
front-right, above the table: +X runs right and up, +Y left and up, +Z up.
"""

from __future__ import annotations

from math import cos, isfinite, nan, radians, sin
from typing import Iterable, Optional

import pyqtgraph as pg

from gui.colors import COLORS

PLANES = {"XY": (0, 1), "XZ": (0, 2), "YZ": (1, 2)}
ISO = "ISO 3D"
VIEWS = (*PLANES, ISO)
_C, _S = cos(radians(30)), sin(radians(30))
AXIS_TRIAD_COLORS = (COLORS["status_warning"], COLORS["status_ok"], COLORS["status_info"])


def project(view: str, p) -> tuple:
    """One 3D point (x, y, z) to plot coordinates (u, v) for ``view``."""
    if view == ISO:
        return ((p[0] - p[1]) * _C, (p[0] + p[1]) * _S + p[2])
    a, b = PLANES[view]
    return (p[a], p[b])


def project_all(view: str, points: Iterable, k: float = 1.0) -> tuple:
    """Lists (us, vs) for a sequence of points, scaled by ``k``."""
    us, vs = [], []
    for p in points:
        u, v = project(view, p)
        us.append(u * k)
        vs.append(v * k)
    return us, vs


def box_corners(limits) -> list:
    (x0, x1), (y0, y1), (z0, z1) = limits
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def box_edges(view: str, limits, k: float = 1.0) -> tuple:
    """The 12 edges of a 3D box as one NaN-separated polyline (connect='finite')."""
    (x0, x1), (y0, y1), (z0, z1) = limits
    edges = []
    for y in (y0, y1):
        for z in (z0, z1):
            edges.append(((x0, y, z), (x1, y, z)))
    for x in (x0, x1):
        for z in (z0, z1):
            edges.append(((x, y0, z), (x, y1, z)))
    for x in (x0, x1):
        for y in (y0, y1):
            edges.append(((x, y, z0), (x, y, z1)))
    us, vs = [], []
    for a, b in edges:
        eu, ev = project_all(view, (a, b), k)
        us += [*eu, nan]
        vs += [*ev, nan]
    return us, vs


def bounds(view: str, points: Iterable, k: float = 1.0) -> Optional[tuple]:
    """((umin, umax), (vmin, vmax)) of the projected points, or None."""
    us, vs = project_all(view, points, k)
    us = [u for u in us if isfinite(u)]
    vs = [v for v in vs if isfinite(v)]
    if not us or not vs:
        return None
    return (min(us), max(us)), (min(vs), max(vs))


def set_view_axes(plot: pg.PlotWidget, view: str, bottom: str, left: str) -> None:
    """Plane views keep labelled axes and grid. The isometric view hides them:
    its screen axes are not machine axes, so their numbers would mislead."""
    iso = view == ISO
    for side, text in (("bottom", bottom), ("left", left)):
        if iso:
            plot.hideAxis(side)
        else:
            plot.showAxis(side)
            plot.setLabel(side, text)
    plot.showGrid(x=not iso, y=not iso, alpha=0.25)


def add_triad(plot: pg.PlotWidget, origin, length_in: float, k: float = 1.0) -> list:
    """X/Y/Z arrows from ``origin`` in the isometric view, labelled. Returns items."""
    items = []
    for i, (name, color) in enumerate(zip("XYZ", AXIS_TRIAD_COLORS)):
        tip = list(origin)
        tip[i] += length_in
        us, vs = project_all(ISO, (origin, tip), k)
        items.append(plot.plot(us, vs, pen=pg.mkPen(color, width=2)))
        label = pg.TextItem(name, color=color, anchor=(0.5, 0.5))
        label.setPos(us[1], vs[1])
        plot.addItem(label, ignoreBounds=True)
        items.append(label)
    return items
