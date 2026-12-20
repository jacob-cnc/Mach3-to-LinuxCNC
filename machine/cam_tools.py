"""CAM tool records (``; CAM_TOOL_V1 ...``) compared with the tool table. No Qt.

The Conversational Mill post writes one structured comment per tool it used
(convmill/posts/linuxcnc.py ``tool_record``), in the program's output units:

    ; CAM_TOOL_V1 T4 UNIT=mm KIND=spot DIA=6.35 A=90 SRC=explicit
    ; CAM_TOOL_V1 T1 UNIT=inch KIND=flat DIA=0.25 FL=0.75 N=3 SRC=explicit
    ; CAM_TOOL_V1 T2 UNIT=inch KIND=untagged DIA=0.5 SRC=untagged

KIND is the tool tag kind (machine/tool_shape.py) when SRC=explicit, else the
status (untagged or invalid). DIA is left out when the CAM had no diameter.
Lengths are in UNIT, A in degrees, N and ROWS are counts.

These records say what the CAM *assumed* when it posted. They are advisory
(lathe A11 rule): a difference is shown beside the tool and never blocks
anything. The controller's readiness comes from executable words only, so a
program without records (handwritten NGC) works the same. Nothing here raises
on bad input: a line that cannot be read becomes a "comparison unavailable"
record instead.

Defaults chosen here (open to Jacob):
- Lengths match within LENGTH_TOL_IN (0.0005 in), angles within ANGLE_TOL_DEG.
- Keys this version does not know are ignored, so a newer CAM that adds a
  field still compares on the fields both sides know.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

from machine.interface import ToolEntry
from machine.tool_shape import KINDS, LABELS, ToolTagError, parse_tag
from machine.units import MM_PER_INCH

RECORD = "CAM_TOOL_V1"
LENGTH_TOL_IN = 0.0005
ANGLE_TOL_DEG = 0.01

EXPLICIT, UNTAGGED, INVALID = "explicit", "untagged", "invalid"
_LENGTH_KEYS = ("CR", "FL", "P", "PMIN", "PMAX", "TL", "OFS", "RCH", "TD")
_COUNT_KEYS = ("N", "ROWS")
_ANGLE_KEYS = ("A",)
_FIELD_KEYS = _LENGTH_KEYS + _COUNT_KEYS + _ANGLE_KEYS
_FIELD_NAMES = {"CR": "corner radius", "FL": "flute length", "P": "pitch",
                "PMIN": "min pitch", "PMAX": "max pitch", "TL": "tooth length",
                "OFS": "tooth offset", "RCH": "reach", "TD": "tip diameter",
                "N": "flutes", "ROWS": "tooth rows", "A": "angle"}

# "; CAM_TOOL_V<n> ..." (the record must be the whole comment)
_LINE = re.compile(r"^\s*;\s*CAM_TOOL_V(\d+)\b(.*)$")
_NUMBER = re.compile(r"^(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$")


@dataclass(frozen=True)
class CamTool:
    """One CAM tool record. ``problem`` set = comparison unavailable."""
    number: Optional[int]          # None when the T word itself is unreadable
    unit: str = ""                 # "inch" | "mm" as written
    kind: str = ""                 # tag kind, or "untagged" / "invalid"
    dia_in: float = 0.0            # 0 = the CAM had no diameter
    fields: dict = field(default_factory=dict)   # tag key -> inch / degrees / count
    line: int = 0                  # 1-based line number in the program
    src: str = ""                  # explicit | untagged | invalid
    problem: str = ""

    @property
    def usable(self) -> bool:
        return not self.problem


@dataclass(frozen=True)
class Difference:
    """One advisory difference for a tool. ``cam``/``table`` are display text
    in the record's own unit ('' when a side has nothing to show)."""
    tool: Optional[int]
    field: str                     # "record", "table", "diameter", "type" or a tag key
    cam: str
    table: str
    text: str


# -- parsing -----------------------------------------------------------------

def parse_cam_tools(ngc_text: str) -> list:
    """Every ``; CAM_TOOL_V1`` record in the program, in order. Never raises."""
    out = []
    if not isinstance(ngc_text, str):
        return out
    for i, raw in enumerate(ngc_text.splitlines(), 1):
        m = _LINE.match(raw)
        if m:
            out.append(_parse_record(m.group(1), m.group(2), i))
    return _flag_duplicates(out)


def _bad(line: int, why: str, number: Optional[int] = None) -> CamTool:
    return CamTool(number, line=line, problem=why)


def _parse_record(version: str, rest: str, line: int) -> CamTool:
    if version != "1":
        return _bad(line, f"CAM_TOOL_V{version} records are not supported")
    words = rest.split()
    if not words or not re.fullmatch(r"T[0-9]+", words[0]):
        return _bad(line, "record has no tool number")
    number = int(words[0][1:])
    if number < 1:
        return _bad(line, "record has no tool number")
    vals = {}
    for w in words[1:]:
        key, eq, value = w.partition("=")
        if not eq or not key or not value:
            return _bad(line, f"unreadable word {w!r}", number)
        if key in vals:
            return _bad(line, f"{key} given twice", number)
        vals[key] = value
    unit = vals.get("UNIT", "").lower()
    if unit not in ("inch", "mm"):
        return _bad(line, f"unit {vals.get('UNIT', '(none)')!r} not supported", number)
    src = vals.get("SRC", "").lower()
    kind = vals.get("KIND", "").lower()
    if src not in (EXPLICIT, UNTAGGED, INVALID):
        return _bad(line, f"source {vals.get('SRC', '(none)')!r} not supported", number)
    if src == EXPLICIT and kind not in KINDS:
        return _bad(line, f"tool type {vals.get('KIND', '(none)')!r} not supported", number)
    if src != EXPLICIT and kind != src:
        return _bad(line, "KIND and SRC disagree", number)
    scale = 1.0 / MM_PER_INCH if unit == "mm" else 1.0
    dia = 0.0
    if "DIA" in vals:
        dia = _number(vals["DIA"])
        if dia is None:
            return _bad(line, f"diameter {vals['DIA']!r} is not a number", number)
        dia *= scale
    fields = {}
    for key in _FIELD_KEYS:
        if key not in vals:
            continue
        if src != EXPLICIT:
            return _bad(line, f"{key} on a {src} record", number)
        v = _number(vals[key])
        if v is None:
            return _bad(line, f"{key}={vals[key]!r} is not a number", number)
        fields[key] = v * scale if key in _LENGTH_KEYS else v
    return CamTool(number, unit, kind, dia, fields, line, src)


def _number(text: str) -> Optional[float]:
    if not _NUMBER.match(text):
        return None
    v = float(text)
    return v if math.isfinite(v) else None


def _flag_duplicates(records: list) -> list:
    """One record per tool. Identical repeats collapse to the first; two
    different records for one tool cannot be trusted, so they become one
    "comparison unavailable" record at the first one's line."""
    groups = {}
    for r in records:
        if r.usable:
            groups.setdefault(r.number, []).append(r)
    out, done = [], set()
    for r in records:
        if not r.usable:
            out.append(r)
            continue
        if r.number in done:
            continue
        done.add(r.number)
        group = groups[r.number]
        if any(_key(g) != _key(r) for g in group):
            r = _bad(r.line, f"T{r.number} has conflicting records", r.number)
        out.append(r)
    return out


def _key(r: CamTool) -> tuple:
    return (r.unit, r.kind, r.dia_in, tuple(sorted(r.fields.items())), r.src)


# -- comparison ----------------------------------------------------------------

def compare(cam_tools: Iterable, tools: Iterable) -> list:
    """Advisory differences between the CAM's records and the tool table.

    One "record" row per unreadable record, one "table" row per recorded tool
    the table lacks, then one row per differing diameter, type or field.
    Matching tools give no rows. Never raises."""
    table = {}
    for t in tools or ():
        if isinstance(t, ToolEntry):
            table[t.number] = t
    out = []
    for cam in cam_tools or ():
        try:
            out.extend(_compare_one(cam, table))
        except Exception as e:  # advisory: never let a comparison stop the Run tab
            out.append(Difference(getattr(cam, "number", None), "record", "", "",
                                  f"comparison unavailable: {e}"))
    return out


def _compare_one(cam: CamTool, table: dict) -> list:
    n = cam.number
    if not cam.usable:
        where = f" (line {cam.line})" if cam.line else ""
        return [Difference(n, "record", "", "",
                           f"comparison unavailable{where}: {cam.problem}")]
    entry = table.get(n)
    if entry is None:
        return [Difference(n, "table", f"T{n}", "",
                           f"CAM record for T{n}, but T{n} is not in the tool table")]
    fmt = _formatter(cam.unit)
    out = []
    if cam.dia_in:
        if entry.diameter_in <= 0:
            out.append(Difference(n, "diameter", fmt(cam.dia_in), "",
                                  f"CAM assumed D{fmt(cam.dia_in)}, table has no diameter"))
        elif abs(cam.dia_in - entry.diameter_in) > LENGTH_TOL_IN:
            out.append(Difference(n, "diameter", fmt(cam.dia_in), fmt(entry.diameter_in),
                                  f"CAM assumed D{fmt(cam.dia_in)}, "
                                  f"table has D{fmt(entry.diameter_in)}"))
    status, spec = _table_tag(entry.comment)
    if cam.src != EXPLICIT or status != EXPLICIT:
        if cam.src != status:
            out.append(Difference(n, "type", _status_text(cam.src, cam.kind),
                                  _status_text(status, spec.kind if spec else ""),
                                  f"CAM read the tool type as "
                                  f"{_status_text(cam.src, cam.kind)}, the table now has "
                                  f"{_status_text(status, spec.kind if spec else '')}"))
        return out
    if cam.kind != spec.kind:
        out.append(Difference(n, "type", LABELS[cam.kind], LABELS[spec.kind],
                              f"CAM assumed a {LABELS[cam.kind].lower()}, "
                              f"table has a {LABELS[spec.kind].lower()}"))
        return out
    given = spec.given()
    for key in _FIELD_KEYS:
        a, b = cam.fields.get(key), given.get(key)
        if a is None and b is None:
            continue
        tol = LENGTH_TOL_IN if key in _LENGTH_KEYS else ANGLE_TOL_DEG if key == "A" else 0
        if a is not None and b is not None and abs(a - b) <= tol:
            continue
        show = (lambda v: f"{v:g} deg") if key == "A" else \
               (lambda v: f"{int(v)}") if key in _COUNT_KEYS else fmt
        ca = show(a) if a is not None else ""
        tb = show(b) if b is not None else ""
        name = _FIELD_NAMES[key]
        text = (f"{name}: CAM {ca or 'not given'}, table {tb or 'not given'}")
        out.append(Difference(n, key, ca, tb, text))
    return out


def _table_tag(comment: str) -> tuple:
    """(status, spec or None) for a table comment, the way the CAM reads it."""
    try:
        tag = parse_tag(comment)
    except ToolTagError:
        return INVALID, None
    if tag is None:
        return UNTAGGED, None
    return EXPLICIT, tag[0]


def _status_text(status: str, kind: str) -> str:
    if status == EXPLICIT and kind in LABELS:
        return LABELS[kind].lower()
    return {UNTAGGED: "untagged", INVALID: "an invalid tag"}.get(status, status or "unknown")


def _formatter(unit: str):
    if unit == "mm":
        return lambda v: f"{v * MM_PER_INCH:.3f} mm"
    return lambda v: f"{v:.4f} in"


def advisory_text(diffs: Iterable, number: int) -> str:
    """One line for a tool's row: its differences joined, '' when none."""
    return "; ".join(d.text for d in diffs if d.tool == number)
