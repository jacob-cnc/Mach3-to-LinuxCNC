"""Mill tool shape for the Tools tab drawing (no Qt).

LinuxCNC's mill tool table has no tool-type field, only number, diameter,
Z length offset and a comment. The shape is read from words in the comment,
so the operator controls it without a new table column:

  ball / ballnose            ball end mill
  bull / corner radius / Rx  bull nose (corner radius from "R0.02" or "CR 0.5mm")
  chamfer / v-bit / engrav   V tool, angle from "90deg" / "60°" (default 90)
  spot                       spot drill (default 90)
  drill                      twist drill (118)
  face / fly / shell         face mill (short and wide)
  tap                        tap
  anything else              flat end mill

The length offset is the gauge-line length (probing.py: tool setter trip
minus the zero-length height), so it is drawn as the real stick-out.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

FLAT, BALL, BULL, VBIT, SPOT, DRILL, FACE, TAP = (
    "flat", "ball", "bull", "vbit", "spot", "drill", "face", "tap")
LABELS = {FLAT: "Flat end mill", BALL: "Ball end mill", BULL: "Bull nose end mill",
          VBIT: "Chamfer / V-bit", SPOT: "Spot drill", DRILL: "Drill",
          FACE: "Face mill", TAP: "Tap"}

NOMINAL_DIAMETER_IN = 0.25       # drawn when the diameter is not set
NOMINAL_LENGTH_IN = 1.5          # drawn when the length is not measured


@dataclass(frozen=True)
class ToolShape:
    kind: str
    diameter_in: float           # as drawn (nominal when not set)
    length_in: float             # gauge line to tip, as drawn
    flute_in: float              # cutting length
    tip_angle_deg: float = 0.0   # included angle for V/spot/drill
    corner_in: float = 0.0       # corner radius (bull) or D/2 (ball)
    diameter_known: bool = True
    length_known: bool = True

    @property
    def label(self) -> str:
        return LABELS[self.kind]

    @property
    def tip_height_in(self) -> float:
        """Axial length of the pointed or rounded tip."""
        r = self.diameter_in / 2
        if self.kind in (VBIT, SPOT, DRILL) and self.tip_angle_deg > 0:
            return r / math.tan(math.radians(self.tip_angle_deg) / 2)
        if self.kind in (BALL, BULL):
            return self.corner_in
        return 0.0

    def outline(self) -> list:
        """Half-profile of the cutting part, (radius, height above the tip),
        from the tip centre up to the top of the flutes. Mirror for the other
        side. Arcs are sampled."""
        r = self.diameter_in / 2
        top = self.flute_in
        if self.kind == BALL or self.kind == BULL:
            c = min(self.corner_in, r)
            pts = [(0.0, 0.0), (r - c, 0.0)]
            for i in range(1, 13):
                a = -math.pi / 2 + (math.pi / 2) * i / 12
                pts.append((r - c + c * math.cos(a), c + c * math.sin(a)))
            return pts + [(r, top)]
        if self.kind in (VBIT, SPOT, DRILL):
            return [(0.0, 0.0), (r, min(self.tip_height_in, top)), (r, top)]
        return [(0.0, 0.0), (r, 0.0), (r, top)]


_ANGLE = re.compile(r"(\d{2,3}(?:\.\d+)?)\s*(?:deg|°|degree)", re.I)
_CORNER = re.compile(r"\b(?:c?r|corner\s*r(?:adius)?)\s*=?\s*(\d*\.?\d+)\s*(mm)?", re.I)


def _has(text: str, *words) -> bool:
    return any(re.search(rf"\b{w}", text) for w in words)


def classify(comment: str) -> tuple:
    """(kind, included angle deg or 0, corner radius in or 0) from a comment."""
    text = comment.lower()
    angle_m = _ANGLE.search(text)
    angle = float(angle_m.group(1)) if angle_m else 0.0
    if _has(text, "ball"):
        return BALL, 0.0, 0.0
    if _has(text, "bull", "corner rad"):
        m = _CORNER.search(text)
        corner = 0.0
        if m:
            corner = float(m.group(1)) / (25.4 if m.group(2) else 1.0)
        return BULL, 0.0, corner
    if _has(text, "chamfer", "v-bit", "vbit", "v bit", "engrav"):
        return VBIT, angle if 0 < angle < 180 else 90.0, 0.0
    if _has(text, "spot"):
        return SPOT, angle if 0 < angle < 180 else 90.0, 0.0
    if _has(text, "drill"):
        return DRILL, angle if 0 < angle < 180 else 118.0, 0.0
    if _has(text, "face", "fly", "shell"):
        return FACE, 0.0, 0.0
    if _has(text, "tap"):
        return TAP, 0.0, 0.0
    return FLAT, 0.0, 0.0


def tool_shape(diameter_in: float, length_in: float, comment: str) -> ToolShape:
    kind, angle, corner = classify(comment or "")
    d_known = diameter_in is not None and math.isfinite(diameter_in) and diameter_in > 0
    l_known = length_in is not None and math.isfinite(length_in) and length_in > 0
    d = float(diameter_in) if d_known else NOMINAL_DIAMETER_IN
    length = float(length_in) if l_known else NOMINAL_LENGTH_IN
    if kind == BALL:
        corner = d / 2
    elif kind == BULL:
        corner = min(corner, d / 2) if corner > 0 else d / 8
    if kind == FACE:
        flute = min(0.4 * d, 0.5 * length)
    elif kind in (DRILL, TAP):
        flute = 0.7 * length
    else:
        flute = min(3.0 * d, 0.6 * length)
    shape = ToolShape(kind, d, length, flute, angle, corner, d_known, l_known)
    if shape.tip_height_in > flute:
        shape = ToolShape(kind, d, length, min(shape.tip_height_in * 1.2, length),
                          angle, corner, d_known, l_known)
    return shape
