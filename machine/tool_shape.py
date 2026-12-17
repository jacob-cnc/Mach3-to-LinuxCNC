"""Mill tool definition (type and its parameters) and drawing shape. No Qt.

Jacob (2026-12-16 23:55Z): tool definitions are explicit fields, not an
open-ended comment. LinuxCNC's mill tool table has only number, diameter, Z
length offset and a comment, so the explicit fields are stored as a fixed
tag at the start of the comment, written and read only by the editor:

    [BULL CR=0.0300 FL=0.7500 N=4] 3/8 carbide       (inches, degrees)

The table stays valid LinuxCNC, the controller's table stays the single
source (no sidecar file to fall out of step), and the operator's free text
after the tag is the "note". Keys: CR corner radius, A point angle,
FL flute length (absent = drawn from the diameter), N flute count.

A comment WITHOUT a tag (older tools) is read by keywords only to pre-fill
the Type field; saving writes the tag. The keywords:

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
from dataclasses import dataclass, replace
from typing import Optional

FLAT, BALL, BULL, VBIT, SPOT, DRILL, FACE, TAP = (
    "flat", "ball", "bull", "vbit", "spot", "drill", "face", "tap")
LABELS = {FLAT: "Flat end mill", BALL: "Ball end mill", BULL: "Bull nose end mill",
          VBIT: "Chamfer / V-bit", SPOT: "Spot drill", DRILL: "Drill",
          FACE: "Face mill", TAP: "Tap"}

KINDS = (FLAT, BALL, BULL, VBIT, SPOT, DRILL, FACE, TAP)
ANGLE_KINDS = (VBIT, SPOT, DRILL)
DEFAULT_ANGLE = {VBIT: 90.0, SPOT: 90.0, DRILL: 118.0}


@dataclass(frozen=True)
class ToolSpec:
    """The explicit fields. 0 means 'not given' for every number."""
    kind: str = FLAT
    corner_in: float = 0.0
    angle_deg: float = 0.0
    flute_in: float = 0.0
    flutes: int = 0


def spec_problem(spec: ToolSpec, diameter_in: float) -> str:
    """Why these fields cannot be saved ('' = fine)."""
    if spec.kind not in KINDS:
        return f"unknown tool type {spec.kind!r}"
    for v in (spec.corner_in, spec.angle_deg, spec.flute_in):
        if not math.isfinite(v) or v < 0:
            return "tool fields must be positive numbers"
    if spec.kind == BULL:
        if not spec.corner_in > 0:
            return "bull nose needs a corner radius"
        if diameter_in > 0 and spec.corner_in > diameter_in / 2 + 1e-9:
            return "corner radius is more than half the diameter"
    if spec.kind in ANGLE_KINDS and not 0 < spec.angle_deg < 180:
        return "point angle must be between 0 and 180 degrees"
    if not 0 <= spec.flutes <= 16:
        return "flutes must be 0-16"
    return ""


_TAG = re.compile(r"^\[([A-Z]+)((?:\s+[A-Z]+=[0-9.]+)*)\]\s?")
# Anything that starts like a tag ("[BULL ...") is held to the strict form.
_TAG_LIKE = re.compile(r"^\[([A-Za-z]+)(?=[\s\]])")
_NUMBER = re.compile(r"^(?:\d+(?:\.\d*)?|\.\d+)$")
_KEYS = {"CR": "corner_in", "A": "angle_deg", "FL": "flute_in", "N": "flutes"}


class ToolTagError(ValueError):
    """A comment that starts like a tool tag but is malformed. Its values are
    never used: a garbled number must not read as a valid 0 (Codex, CAM 0.2)."""


def parse_tag(comment: str) -> Optional[tuple]:
    """Strict read of the tag: (spec, note), None when the comment has no tag,
    ToolTagError when it starts like a tag but anything in it is malformed:
    bad or duplicate key, a key that does not belong to the type, a number
    that is not plain decimal, a non-integer flute count, or values that
    spec_problem() refuses."""
    comment = comment or ""
    like = _TAG_LIKE.match(comment)
    if not like or like.group(1).lower() not in KINDS:
        return None
    m = _TAG.match(comment)
    if not m or m.group(1) != like.group(1):
        raise ToolTagError(f"malformed tool tag {comment.split(']')[0]}]")
    kind = m.group(1).lower()
    vals = {}
    for kv in m.group(2).split():
        key, _, text = kv.partition("=")
        if key not in _KEYS:
            raise ToolTagError(f"unknown tool tag field {key}")
        if key in vals:
            raise ToolTagError(f"tool tag field {key} given twice")
        if not _NUMBER.match(text):
            raise ToolTagError(f"tool tag {key}={text} is not a number")
        if key == "N" and not text.isdigit():
            raise ToolTagError(f"tool tag N={text} is not a whole flute count")
        if (key == "CR" and kind != BULL) or (key == "A" and kind not in ANGLE_KINDS):
            raise ToolTagError(f"tool tag {key} does not apply to {kind}")
        vals[key] = int(text) if key == "N" else float(text)
    spec = ToolSpec(kind, **{_KEYS[k]: v for k, v in vals.items()})
    why = spec_problem(spec, 0.0)
    if why:
        raise ToolTagError(f"tool tag: {why}")
    return spec, comment[m.end():]


def tag_problem(comment: str) -> str:
    """Why this comment's tag cannot be used ('' = no tag or a good one)."""
    try:
        parse_tag(comment)
    except ToolTagError as e:
        return str(e)
    return ""


def format_comment(spec: ToolSpec, note: str) -> str:
    """The table comment for these fields and the free-text note."""
    parts = [spec.kind.upper()]
    if spec.kind == BULL and spec.corner_in > 0:
        parts.append(f"CR={spec.corner_in:.4f}")
    if spec.kind in ANGLE_KINDS and spec.angle_deg > 0:
        parts.append(f"A={spec.angle_deg:g}")
    if spec.flute_in > 0:
        parts.append(f"FL={spec.flute_in:.4f}")
    if spec.flutes > 0:
        parts.append(f"N={spec.flutes}")
    note = note.strip()
    return f"[{' '.join(parts)}]" + (f" {note}" if note else "")


def parse_comment(comment: str) -> tuple:
    """(spec, note, tagged). Untagged comments are guessed from keywords.

    A malformed tag is NOT tagged and its values are not used: the type
    alone is kept, every number stays 'not given', and the whole comment is
    returned as the note so nothing is lost. tag_problem() says why."""
    comment = comment or ""
    try:
        tag = parse_tag(comment)
    except ToolTagError:
        return ToolSpec(_TAG_LIKE.match(comment).group(1).lower()), comment, False
    if tag is not None:
        return tag[0], tag[1], True
    kind, angle, corner = classify(comment)
    return ToolSpec(kind, corner, angle), comment, False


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


def tool_shape(diameter_in: float, length_in: float, spec) -> ToolShape:
    """Drawing shape. ``spec`` is a ToolSpec, or a table comment to parse."""
    if not isinstance(spec, ToolSpec):
        spec = parse_comment(spec or "")[0]
    kind, angle, corner = spec.kind, spec.angle_deg, spec.corner_in
    if kind in ANGLE_KINDS and not 0 < angle < 180:
        angle = DEFAULT_ANGLE[kind]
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
    if spec.flute_in > 0:
        flute = min(spec.flute_in, length)
    shape = ToolShape(kind, d, length, flute, angle, corner, d_known, l_known)
    if shape.tip_height_in > shape.flute_in:
        shape = ToolShape(kind, d, length, min(shape.tip_height_in * 1.2, length),
                          angle, corner, d_known, l_known)
    return shape
