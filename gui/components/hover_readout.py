"""Hover readout for pyqtgraph plots: crosshair and the coordinate pair at the cursor.

Adapted from the lathe's graph_widget.py (Industry CAM Engine): two faint
crosshair lines follow the mouse and a small label beside the cursor shows
the plot coordinates under it. Mill change (Jacob, 2026-12-16): used on every
graph in the GUI, and the label shows at once instead of after the lathe's
1.5 s idle delay. Display only.

    attach_hover(plot_widget, lambda x, y: f"X {x:.4f}  Y {y:.4f}")
"""

from __future__ import annotations

from typing import Callable, Optional

import pyqtgraph as pg
from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtWidgets import QLabel

from gui.colors import COLORS, FONTS

Formatter = Callable[[float, float], str]


class HoverReadout(QObject):
    def __init__(self, plot: pg.PlotWidget, fmt: Formatter) -> None:
        super().__init__(plot)
        self.plot = plot
        self.fmt = fmt
        pen = pg.mkPen(COLORS["graph_crosshair"], width=1)
        self.vline = pg.InfiniteLine(angle=90, movable=False, pen=pen)
        self.hline = pg.InfiniteLine(angle=0, movable=False, pen=pen)
        self.label = QLabel(plot)
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.label.setStyleSheet(
            f"background-color: {COLORS['bg_panel']}; color: {COLORS['text_primary']};"
            f" border: 1px solid {COLORS['border_normal']}; border-radius: 3px;"
            f" padding: 2px 5px; font-family: {FONTS['mono_family']};")
        self.last: Optional[tuple] = None
        self.hide()
        plot.scene().sigMouseMoved.connect(self.on_moved)
        plot.viewport().installEventFilter(self)

    def _ensure_lines(self) -> None:
        # plot.clear() (used by redraws) drops every item, the crosshair included.
        for line in (self.vline, self.hline):
            if line.scene() is None:
                self.plot.addItem(line, ignoreBounds=True)

    def hide(self) -> None:
        self.label.hide()
        self.vline.hide()
        self.hline.hide()
        self.last = None

    def on_moved(self, scene_pos) -> None:
        vb = self.plot.getViewBox()
        if not vb.sceneBoundingRect().contains(scene_pos):
            self.hide()
            return
        pt = vb.mapSceneToView(scene_pos)
        x, y = pt.x(), pt.y()
        self._ensure_lines()
        self.vline.setPos(x)
        self.hline.setPos(y)
        self.vline.show()
        self.hline.show()
        self.last = (x, y)
        try:
            text = self.fmt(x, y)
        except Exception:  # noqa: BLE001 - a bad formatter must not break the plot
            text = f"{x:.4f}, {y:.4f}"
        self.label.setText(text)
        self.label.adjustSize()
        local = self.plot.mapFromScene(scene_pos)
        px, py = int(local.x()) + 15, int(local.y()) - self.label.height() - 6
        if px + self.label.width() > self.plot.width():
            px = int(local.x()) - self.label.width() - 15
        if py < 0:
            py = int(local.y()) + 15
        self.label.move(px, py)
        self.label.show()
        self.label.raise_()

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Leave:
            self.hide()
        return False


def attach_hover(plot: pg.PlotWidget, fmt: Formatter) -> HoverReadout:
    """Give ``plot`` a crosshair and cursor coordinate label; returns the readout."""
    plot.hover = HoverReadout(plot, fmt)
    return plot.hover
