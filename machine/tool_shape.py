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

Thread and chamfer mills (agreed with the Conversational Mill CAM, Q1,
2026-12-17; its convmill/tools/contract.py reads the same tags):

    [THREAD A=60 ROWS=1 TL=0.0300 OFS=0.0150 RCH=0.6000]   single form
    [THREAD A=60 ROWS=4 P=0.0500 TL=0.2000 RCH=0.7500]     multi form
    [CHAMFER A=90 TD=0.0200 RCH=0.5000]

THREAD: A form angle, ROWS tooth rows (1 = single form), P pitch (needed
when ROWS > 1), PMIN/PMAX optional pitch range, TL tooth length, OFS tip to
lowest tooth, RCH usable reach. CHAMFER: A included angle, TD tip diameter,
RCH reach. Required: BULL CR; THREAD A, ROWS, TL; CHAMFER A.

A comment that starts with "[...]" is a tag. Any unknown kind or key, a
duplicate key, a value that is not a plain decimal or a failed field check
makes the whole tag invalid: none of its numbers are used (never read as 0).
The fixed kind/key set is the version; there is no V= key.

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

FLAT, BALL, BULL, VBIT, SPOT, DRILL, FACE, TAP, THREAD, CHAMFER = (
    "flat", "ball", "bull", "vbit", "spot", "drill", "face", "tap", "thread", "chamfer")
LABELS = {FLAT: "Flat end mill", BALL: "Ball end mill", BULL: "Bull nose end mill",
          VBIT: "V-bit", SPOT: "Spot drill", DRILL: "Drill",
          FACE: "Face mill", TAP: "Tap", THREAD: "Thread mill", CHAMFER: "Chamfer mill"}

KINDS = (FLAT, BALL, BULL, VBIT, SPOT, DRILL, FACE, TAP, THREAD, CHAMFER)
ANGLE_KINDS = (VBIT, SPOT, DRILL, THREAD, CHAMFER)
DEFAULT_ANGLE = {VBIT: 90.0, SPOT: 90.0, DRILL: 118.0, THREAD: 60.0, CHAMFER: 90.0}

# Tag keys -> ToolSpec fields. FL and N are common to every kind.
_FIELD = {"CR": "corner_in", "A": "angle_deg", "FL": "flute_in", "N": "flutes",
          "ROWS": "rows", "P": "pitch_in", "PMIN": "pmin_in", "PMAX": "pmax_in",
          "TL": "tooth_in", "OFS": "ofs_in", "RCH": "reach_in", "TD": "tip_in"}
_COMMON = ("FL", "N")
KEYS = {FLAT: (), BALL: (), BULL: ("CR",), VBIT: ("A",), SPOT: ("A",), DRILL: ("A",),
        FACE: (), TAP: (),
        THREAD: ("A", "ROWS", "P", "PMIN", "PMAX", "TL", "OFS", "RCH"),
        CHAMFER: ("A", "TD", "RCH")}
REQUIRED = {BULL: ("CR",), THREAD: ("A", "ROWS", "TL"), CHAMFER: ("A",)}


@dataclass(frozen=True)
class ToolSpec:
    """The explicit fields. 0 means 'not given' for every number."""
    kind: str = FLAT
    corner_in: float = 0.0
    angle_deg: float = 0.0
    flute_in: float = 0.0
    flutes: int = 0
    rows: int = 0                # THREAD tooth rows (1 = single form)
    pitch_in: float = 0.0        # THREAD P (multi form)
    pmin_in: float = 0.0         # THREAD optional pitch range
    pmax_in: float = 0.0
    tooth_in: float = 0.0        # THREAD TL tooth length
    ofs_in: float = 0.0          # THREAD OFS tip to lowest tooth
    reach_in: float = 0.0        # THREAD/CHAMFER RCH usable reach
    tip_in: float = 0.0          # CHAMFER TD tip diameter

    def given(self) -> dict:
        """Tag key -> value for every field set (non-zero) on this kind."""
        out = {}
        for key in KEYS.get(self.kind, ()) + _COMMON:
            v = getattr(self, _FIELD[key])
            if v:
                out[key] = v
        return out


def spec_problem(spec: ToolSpec, diameter_in: float) -> str:
    """Why these fields cannot be saved ('' = fine). Same checks as the CAM's
    convmill/tools/contract.check_fields."""
    if spec.kind not in KINDS:
        return f"unknown tool type {spec.kind!r}"
    for f in ("corner_in", "angle_deg", "flute_in", "pitch_in", "pmin_in", "pmax_in",
              "tooth_in", "ofs_in", "reach_in", "tip_in"):
        v = getattr(spec, f)
        if not math.isfinite(v) or v < 0:
            return "tool fields must be positive numbers"
    given = spec.given()
    missing = [k for k in REQUIRED.get(spec.kind, ()) if k not in given]
    if missing:
        return f"{LABELS[spec.kind]} needs {', '.join(_NAMES[k] for k in missing)}"
    if spec.kind == BULL and diameter_in > 0 and spec.corner_in > diameter_in / 2 + 1e-9:
        return "corner radius is more than half the diameter"
    if "A" in given and not 0 < spec.angle_deg < 180:
        return "point angle must be between 0 and 180 degrees"
    if not 0 <= spec.flutes <= 16:
        return "flutes must be 0-16"
    if spec.kind == THREAD:
        if spec.rows > 1 and not spec.pitch_in > 0:
            return "a multi-form thread mill needs its pitch P"
        if spec.pmin_in and spec.pmax_in and spec.pmin_in > spec.pmax_in:
            return "PMIN is larger than PMAX"
    if spec.kind == CHAMFER and diameter_in > 0 and spec.tip_in >= diameter_in:
        return "tip diameter must be smaller than the diameter"
    return ""


_NAMES = {"CR": "a corner radius", "A": "an angle", "ROWS": "tooth rows",
          "TL": "a tooth length"}


_TAG = re.compile(r"^\[([^\]]*)\]\s?")
_KV = re.compile(r"^([A-Z]+)=([0-9]+(?:\.[0-9]*)?|\.[0-9]+)$")


# Tag format version (CAM contract 0599282): V is optional on every kind and,
# when present, must be exactly 1; no V reads as version 1. Not a tool field.
# The editor writes V=1 on new THREAD and CHAMFER tags.
TAG_VERSION = 1
VERSIONED_KINDS = (THREAD, CHAMFER)


class ToolTagError(ValueError):
    """A comment that starts with a tag that is malformed. Its values are
    never used: a garbled number must not read as a valid 0 (Codex, CAM 0.2)."""


def parse_tag(comment: str) -> Optional[tuple]:
    """Strict read of the tag: (spec, note), None when the comment has no
    tag, ToolTagError when the tag is malformed. Mirrors the CAM's
    convmill/tools/contract.parse_tag so both read a comment the same way."""
    comment = comment or ""
    m = _TAG.match(comment)
    if not m:
        return None
    tokens = m.group(1).split()
    if not tokens:
        raise ToolTagError("empty tool tag")
    kind = tokens[0].lower()
    if kind not in KINDS:
        raise ToolTagError(f"unknown tool type {tokens[0]!r}")
    vals = {}
    for tok in tokens[1:]:
        kv = _KV.match(tok)
        if not kv:
            raise ToolTagError(f"malformed tool tag field {tok!r}")
        key, raw = kv.groups()
        if key not in KEYS[kind] + _COMMON + ("V",):
            raise ToolTagError(f"{key} is not a {LABELS[kind]} field")
        if key in vals:
            raise ToolTagError(f"tool tag field {key} given twice")
        v = float(raw)
        if key == "V":
            vals[key] = v
            continue
        if key in ("N", "ROWS"):
            if v != int(v):
                raise ToolTagError(f"tool tag {key}={raw} is not a whole number")
            v = int(v)
        vals[key] = v
    version = vals.pop("V", TAG_VERSION)
    if version != TAG_VERSION:
        shown = int(version) if version == int(version) else version
        raise ToolTagError(f"unsupported tag version V={shown}")
    spec = ToolSpec(kind, **{_FIELD[k]: v for k, v in vals.items()})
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
    for key, v in spec.given().items():
        if key == "A":
            parts.append(f"A={v:g}")
        elif key in ("N", "ROWS"):
            parts.append(f"{key}={int(v)}")
        else:
            parts.append(f"{key}={v:.4f}")
    if spec.kind in VERSIONED_KINDS:
        parts.append(f"V={TAG_VERSION}")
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
        first = (_TAG.match(comment).group(1).split() or [""])[0].lower()
        return ToolSpec(first if first in KINDS else FLAT), comment, False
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
    tip_in: float = 0.0          # chamfer mill flat tip diameter

    @property
    def label(self) -> str:
        return LABELS[self.kind]

    @property
    def tip_height_in(self) -> float:
        """Axial length of the pointed or rounded tip."""
        r = self.diameter_in / 2
        if self.kind in (VBIT, SPOT, DRILL, CHAMFER) and self.tip_angle_deg > 0:
            flat = min(self.tip_in / 2, r) if self.kind == CHAMFER else 0.0
            return (r - flat) / math.tan(math.radians(self.tip_angle_deg) / 2)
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
        if self.kind == CHAMFER:
            flat = min(self.tip_in / 2, r)
            return [(0.0, 0.0), (flat, 0.0), (r, min(self.tip_height_in, top)), (r, top)]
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
    if _has(text, "thread"):
        return THREAD, angle if 0 < angle < 180 else 60.0, 0.0
    if _has(text, "chamfer"):
        return CHAMFER, angle if 0 < angle < 180 else 90.0, 0.0
    if _has(text, "v-bit", "vbit", "v bit", "engrav"):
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
    if kind == THREAD and spec.tooth_in > 0:
        flute = min(spec.ofs_in + spec.tooth_in, length)      # the tooth band
    if spec.flute_in > 0:
        flute = min(spec.flute_in, length)
    tip = spec.tip_in if kind == CHAMFER else 0.0
    shape = ToolShape(kind, d, length, flute, angle, corner, d_known, l_known, tip)
    if shape.tip_height_in > shape.flute_in:
        shape = ToolShape(kind, d, length, min(shape.tip_height_in * 1.2, length),
                          angle, corner, d_known, l_known, tip)
    return shape
