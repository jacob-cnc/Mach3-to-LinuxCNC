"""Open the offline/SIM window at the machine screen's real physical size.

The mill runs on a 15.6 inch 1920x1080 panel (Jacob, 2026-12-16), about
141 pixels per inch. On a desktop monitor with a different pixel density the
pixel-exact 1920x1080 window looks larger or smaller than it will on the
machine. Here Qt draws the same 1920x1080 layout scaled by
QT_SCALE_FACTOR = monitor DPI / panel DPI, so it measures the same as the panel
(same layout, same text wrap; only the drawing scale changes).

Only enlargement is possible. Qt 5 cannot draw below scale 1.0: geometry
shrinks but text stays full size, so widgets clip their text (the mode picker
opened tiny with cut-off text, Jacob 2026-12-16). On a monitor less dense than
the panel the window stays pixel-exact and looks somewhat larger than on the
machine.

Windows desktop only, never in live mode. Must run before QApplication.
Set MILL_TRUE_SIZE=0 to keep plain pixels, or QT_SCALE_FACTOR yourself.
"""

from __future__ import annotations

import logging
import math
import os
import sys
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

PANEL_DIAGONAL_IN = 15.6
PANEL_PX = (1920, 1080)
PANEL_DPI = math.hypot(*PANEL_PX) / PANEL_DIAGONAL_IN          # ~141.2
FRAME_ALLOWANCE_PX = (16, 80)            # window frame, title bar and taskbar


def scale_factor(monitor_px: Tuple[int, int], monitor_mm: Tuple[float, float]) -> Optional[float]:
    """QT_SCALE_FACTOR that makes the panel layout its real size here.

    None when the monitor reports no usable size, is less dense than the panel
    (Qt 5 cannot scale below 1.0), or already matches (within 5%).
    Enlargement is capped so the whole window still fits on the monitor.
    """
    (pw, ph), (mw, mh) = monitor_px, monitor_mm
    if pw <= 0 or ph <= 0 or mw < 100 or mh < 60:   # missing or bogus EDID size
        return None
    dpi = pw / (mw / 25.4)
    if not 50 <= dpi <= 400:
        return None
    f = dpi / PANEL_DPI
    if f < 1.0:                   # Qt 5 shrinks geometry but not text below 1.0
        return None
    fit = min((pw - FRAME_ALLOWANCE_PX[0]) / PANEL_PX[0],
              (ph - FRAME_ALLOWANCE_PX[1]) / PANEL_PX[1])
    f = min(f, max(fit, 1.0))     # never shrink below pixel-exact just to fit
    if abs(f - 1.0) < 0.05:
        return None
    return round(f, 3)


def _windows_primary_monitor() -> Optional[Tuple[Tuple[int, int], Tuple[float, float]]]:
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)   # per-monitor; Qt sets the same
        except Exception:
            pass
        user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        hdc = user32.GetDC(0)
        try:
            HORZSIZE, VERTSIZE, DESKTOPVERTRES, DESKTOPHORZRES = 4, 6, 117, 118
            mm = (gdi32.GetDeviceCaps(hdc, HORZSIZE), gdi32.GetDeviceCaps(hdc, VERTSIZE))
            px = (gdi32.GetDeviceCaps(hdc, DESKTOPHORZRES), gdi32.GetDeviceCaps(hdc, DESKTOPVERTRES))
        finally:
            user32.ReleaseDC(0, hdc)
        return px, mm
    except Exception:
        logger.exception("Could not read the monitor size")
        return None


def apply(mode: Optional[str]) -> Optional[float]:
    """Set QT_SCALE_FACTOR for offline/SIM on Windows. Returns the factor used."""
    if (sys.platform != "win32" or mode == "live" or "QT_SCALE_FACTOR" in os.environ
            or os.environ.get("MILL_TRUE_SIZE", "1") == "0"):
        return None
    info = _windows_primary_monitor()
    if info is None:
        return None
    f = scale_factor(*info)
    if f is not None:
        os.environ["QT_SCALE_FACTOR"] = str(f)
        logger.info("True size: monitor %sx%s px, %sx%s mm -> QT_SCALE_FACTOR %s",
                    *info[0], *info[1], f)
    return f
