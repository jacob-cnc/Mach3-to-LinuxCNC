"""Inch-native unit handling (decision D03, PROJECT_PLAN "Inch and metric behavior").

Every linear quantity inside machine/ is stored in inches (positions,
increments, offsets) or inches per second / per minute (velocities, feeds).
Millimetres exist only at the display boundary and are produced with the exact
factor 25.4. Nothing in this module issues commands or changes machine state:
switching the display unit is purely presentational.
"""

from __future__ import annotations

from decimal import Decimal
from enum import Enum

MM_PER_INCH = 25.4


class DisplayUnits(Enum):
    INCH = "in"
    MM = "mm"


def to_display(value_in: float, units: DisplayUnits) -> float:
    """Inches -> display units (exact factor, no rounding)."""
    return value_in * MM_PER_INCH if units is DisplayUnits.MM else value_in


def from_display(value: float, units: DisplayUnits) -> float:
    """Display units -> inches (exact factor, no rounding)."""
    return value / MM_PER_INCH if units is DisplayUnits.MM else value


def length_decimals(units: DisplayUnits) -> int:
    """DRO decimals: 4 for inch, 3 for mm (Industry CAM convention)."""
    return 3 if units is DisplayUnits.MM else 4


def format_length(value_in: float, units: DisplayUnits, sign: bool = True) -> str:
    """Format a position or offset for a DRO."""
    # Convert before display rounding in decimal so 1/16 in is exactly
    # 1.5875 mm at the tie. Keep the original inch value for all commands.
    v = (Decimal(str(value_in)) * Decimal("25.4")
         if units is DisplayUnits.MM else value_in)
    d = length_decimals(units)
    if abs(v) < (Decimal("0.0005") if units is DisplayUnits.MM else 0.00005):
        v = 0.0  # avoid "-0.0000"
    return f"{v:+.{d}f}" if sign else f"{v:.{d}f}"


def format_increment(value_in: float, units: DisplayUnits) -> str:
    """Format a jog increment WITHOUT rounding it to DRO precision.

    0.001 in must read 0.0254 mm, never 0.025 mm (software-interface.md,
    first demonstration). Trailing zeros are trimmed, up to 6 decimals.
    """
    v = to_display(value_in, units)
    text = f"{v:.6f}".rstrip("0").rstrip(".")
    return f"{text} {units.value}"


def format_feed(value_in_per_min: float, units: DisplayUnits) -> str:
    """Linear feed per minute: 10 in/min displays as 254 mm/min."""
    v = to_display(value_in_per_min, units)
    d = 0 if units is DisplayUnits.MM else 1
    return f"{v:.{d}f} {units.value}/min"
