"""Bundled UI fonts: Inter and JetBrains Mono (Regular and Bold).

The theme names these families (``gui/colors.py``). Without them installed,
Windows falls back to Segoe UI and Consolas, whose wider metrics pushed the
pinned 1920 x 1080 window past the lathe screen. Shipping the fonts makes text
metrics the same on the Debian machine PC, the Windows dev PC and CI.

Both fonts are under the SIL Open Font License 1.1 (see LICENSE-*.txt; files
from Debian fonts-inter 4.0+ds-1 and fonts-jetbrains-mono 2.304+ds-4).
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

FONT_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_FILES = ("Inter-Regular.otf", "Inter-Bold.otf",
              "JetBrainsMono-Regular.ttf", "JetBrainsMono-Bold.ttf")

_loaded: tuple = ()


def load_bundled_fonts() -> tuple:
    """Register the bundled fonts once per process; returns the family names."""
    global _loaded
    if _loaded:
        return _loaded
    from PyQt5.QtGui import QFontDatabase  # noqa: PLC0415 - needs a QApplication
    families = set()
    for name in FONT_FILES:
        fid = QFontDatabase.addApplicationFont(os.path.join(FONT_DIR, name))
        if fid < 0:
            logger.warning("Could not load bundled font %s", name)
            continue
        families.update(QFontDatabase.applicationFontFamilies(fid))
    _loaded = tuple(sorted(families))
    return _loaded
