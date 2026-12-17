"""Side view of a mill tool for the Tools tab (Jacob, 2026-12-16 23:45Z).

Like the lathe's insert preview (Industry CAM Engine
gui/components/orientation_graphic.py) but for a mill cutter: the tool hangs
from the spindle gauge line at true proportions, scaled to fit. The shape
comes from machine/tool_shape.py (read from the comment); the length is the
gauge-line length offset. A cross marks the controlled point (tip centre),
which is what the DRO reports with G43 active.
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QSizePolicy, QWidget

from gui.colors import COLORS
from gui.unit_state import UnitState
from machine.tool_shape import FACE, TAP, ToolShape, tool_shape

_CUTTER_FILL = QColor("#C9A23C")      # carbide gold, as the lathe insert
_CUTTER_LINE = QColor("#F2DFA0")
_SHANK_FILL = QColor("#8DA4BC")
_EDGE = QColor("#E56E72")
_HOLDER = QColor("#4C6A86")


class ToolView(QWidget):
    """Draws one ToolEntry-like tool: diameter, gauge length and comment."""

    def __init__(self, units: UnitState, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.units = units
        self.setMinimumSize(220, 240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.number = 0
        self.shape: ToolShape = tool_shape(0.0, 0.0, "")
        self.setToolTip("Tool shape is read from the comment: ball, bull R0.02, chamfer 90deg, "
                        "spot, drill, face, tap. Otherwise a flat end mill.")
        units.changed.connect(lambda _u: self.update())

    def set_tool(self, number: int, diameter_in: float, length_in: float, spec) -> None:
        """``spec``: a machine.tool_shape.ToolSpec (or a table comment)."""
        self.number = number
        self.shape = tool_shape(diameter_in, length_in, spec)
        self.update()

    def notes(self) -> list:
        out = []
        if not self.shape.diameter_known:
            out.append("Diameter not set: drawn at a nominal size")
        if not self.shape.length_known:
            out.append("Length not measured: drawn at a nominal length")
        return out

    def _shank_r(self) -> float:
        sh = self.shape
        if sh.kind == FACE:              # arbor, narrower than the cutter body
            return min(sh.diameter_in / 2, max(sh.diameter_in / 5, 0.1875))
        return sh.diameter_in / 2

    # ------------------------------------------------------------- drawing
    def paintEvent(self, _ev) -> None:
        sh = self.shape
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(COLORS["graph_bg"]))
        w, h = self.width(), self.height()
        notes = self.notes()
        top, holder_h = 30, 26
        gauge_y = top + holder_h
        bottom = 30 + 16 * len(notes)
        dim_w = 70                                   # room for the length dimension
        avail_h = max(h - gauge_y - bottom, 20)
        avail_w = max(w - 2 * dim_w, 20)
        s = min(avail_h / sh.length_in, avail_w / sh.diameter_in)   # px per inch
        cx = w / 2
        tip_y = gauge_y + sh.length_in * s

        def pt(r: float, z: float) -> QPointF:      # z = height above the tip
            return QPointF(cx + r * s, tip_y - z * s)

        # Title
        p.setPen(QColor(COLORS["text_primary"]))
        title = f"T{self.number}  {sh.label}" if self.number else sh.label
        p.drawText(QRectF(6, 4, w - 12, 20), Qt.AlignLeft | Qt.AlignVCenter, title)

        # Spindle nose / collet nut above the gauge line (schematic, not to scale)
        # ER-style collet nut, about 1.4 in across, never narrower than the shank
        nut_w = min(max(1.4 * s, 40, (shank_r := self._shank_r()) * 2 * s + 12), avail_w)
        p.setPen(QPen(QColor(COLORS["border_normal"]), 1))
        p.setBrush(_HOLDER)
        p.drawPolygon(QPolygonF([QPointF(cx - nut_w / 2, top), QPointF(cx + nut_w / 2, top),
                                 QPointF(cx + nut_w / 2.6, gauge_y),
                                 QPointF(cx - nut_w / 2.6, gauge_y)]))
        dash = QPen(QColor(COLORS["text_subtle"]), 1, Qt.DashLine)
        p.setPen(dash)
        p.drawLine(QPointF(8, gauge_y), QPointF(w - 8, gauge_y))
        p.setPen(QColor(COLORS["text_subtle"]))
        p.drawText(QRectF(8, gauge_y - 16, 90, 14), Qt.AlignLeft | Qt.AlignVCenter, "Gauge line")

        # Shank from the top of the flutes to the gauge line
        p.setPen(QPen(QColor(COLORS["border_normal"]), 1))
        p.setBrush(_SHANK_FILL)
        p.drawRect(QRectF(pt(-shank_r, sh.length_in), pt(shank_r, sh.flute_in)))

        # Cutting part: the half profile mirrored
        half = sh.outline()
        path = QPainterPath(pt(-half[-1][0], half[-1][1]))
        for r, z in reversed(half):
            path.lineTo(pt(-r, z))
        for r, z in half:
            path.lineTo(pt(r, z))
        path.closeSubpath()
        p.setPen(QPen(_CUTTER_LINE, 1))
        p.setBrush(_CUTTER_FILL)
        p.drawPath(path)
        # Helix (or thread) lines inside the cutter
        p.save()
        p.setClipPath(path)
        p.setPen(QPen(QColor(0, 0, 0, 90), 1.5))
        pitch = max(sh.diameter_in * s * (0.25 if sh.kind == TAP else 0.6), 4)
        x0, x1 = cx - sh.diameter_in * s / 2, cx + sh.diameter_in * s / 2
        y = tip_y - sh.flute_in * s - (x1 - x0)
        while y < tip_y + (x1 - x0):
            p.drawLine(QPointF(x0, y + (x1 - x0) * 0.5), QPointF(x1, y))
            y += pitch
        p.restore()
        # Cutting edge along the tip profile
        edge = QPainterPath(pt(-half[0][0], half[0][1]))
        for r, z in half[:-1]:
            edge.lineTo(pt(-r, z))
        edge.moveTo(pt(half[0][0], half[0][1]))
        for r, z in half[:-1]:
            edge.lineTo(pt(r, z))
        p.setPen(QPen(_EDGE, 2.5))
        p.setBrush(Qt.NoBrush)
        p.drawPath(edge)

        # Controlled point
        p.setPen(QPen(QColor(COLORS["text_primary"]), 1.5))
        p.drawLine(QPointF(cx - 8, tip_y), QPointF(cx + 8, tip_y))
        p.drawLine(QPointF(cx, tip_y - 8), QPointF(cx, tip_y + 8))

        # Length dimension on the right
        accent = QColor(COLORS["border_focused"])
        p.setPen(QPen(accent, 1))
        dx = cx + max(sh.diameter_in * s / 2, nut_w / 2.6) + 14
        p.drawLine(QPointF(dx, gauge_y), QPointF(dx, tip_y))
        for y, d in ((gauge_y, 1), (tip_y, -1)):
            p.drawLine(QPointF(dx - 4, y + 6 * d), QPointF(dx, y))
            p.drawLine(QPointF(dx + 4, y + 6 * d), QPointF(dx, y))
        p.drawLine(QPointF(cx + 10, tip_y), QPointF(dx + 4, tip_y))
        p.drawText(QRectF(dx + 4, (gauge_y + tip_y) / 2 - 18, w - dx - 6, 36),
                   Qt.AlignLeft | Qt.AlignVCenter,
                   f"L {self.units.length(sh.length_in, sign=False)}"
                   + ("" if sh.length_known else "\n(nominal)"))
        # Diameter dimension under the tip
        dy = tip_y + 12
        p.drawLine(QPointF(pt(-sh.diameter_in / 2, 0).x(), dy),
                   QPointF(pt(sh.diameter_in / 2, 0).x(), dy))
        p.drawText(QRectF(4, dy + 1, w - 8, 16), Qt.AlignHCenter | Qt.AlignTop,
                   f"\u00d8 {self.units.length(sh.diameter_in, sign=False)}"
                   + ("" if sh.diameter_known else " (nominal)"))

        # Notes
        p.setPen(QColor(COLORS["status_warning"]))
        for i, note in enumerate(notes):
            p.drawText(QRectF(6, h - 16 * (len(notes) - i) - 2, w - 12, 16),
                       Qt.AlignLeft | Qt.AlignVCenter, note)
        p.end()
