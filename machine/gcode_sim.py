"""Minimal G-code reader for the offline mock and the editor preview.

This is NOT the LinuxCNC interpreter and must never be used to qualify a
program. It understands enough to animate the mock and draw a rough preview:
G0/G1/G2/G3 (arcs drawn as segments), G20/G21, G90/G91, F, S, M3/M4/M5,
M8/M9, M2/M30, T/M6 and comments. Anything else is reported as unsupported so
the operator sees the limitation. In SIM mode LinuxCNC's own interpreter is
authoritative.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Optional

from machine.units import MM_PER_INCH

_WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
_PAREN = re.compile(r"\([^)]*\)")

SUPPORTED_G = {0, 1, 2, 3, 17, 20, 21, 40, 49, 54, 80, 90, 91, 94}
SUPPORTED_M = {0, 1, 2, 3, 4, 5, 6, 8, 9, 30}


@dataclass
class Move:
    kind: str                     # "rapid" | "feed" | "arc"
    start: tuple                  # work coords, inches
    end: tuple
    feed_in_min: float = 0.0
    points: list = field(default_factory=list)   # arc polyline incl. end


@dataclass
class Block:
    line: int                     # 1-based source line
    text: str
    moves: list = field(default_factory=list)
    spindle: Optional[int] = None   # -1/0/1 when the block changes it
    rpm: Optional[float] = None
    coolant: Optional[bool] = None
    units: Optional[str] = None     # "G20"/"G21" when changed
    end_program: bool = False
    unsupported: list = field(default_factory=list)


def strip_comment(line: str) -> str:
    line = _PAREN.sub(" ", line)
    return line.split(";", 1)[0].strip()


class Reader:
    """Stateful reader. Positions are work coordinates in inches."""

    def __init__(self, start=(0.0, 0.0, 0.0), units: str = "G20") -> None:
        self.pos = list(start)
        self.units = units
        self.absolute = True
        self.motion = 0
        self.feed = 0.0            # in/min

    def _len(self, v: float) -> float:
        return v / MM_PER_INCH if self.units == "G21" else v

    def read_line(self, line_no: int, raw: str) -> Block:
        blk = Block(line_no, raw.rstrip("\n"))
        code = strip_comment(raw)
        if not code or code.startswith("%"):
            return blk
        words = [(w.upper(), float(v)) for w, v in _WORD.findall(code)]
        axes: dict = {}
        ij: dict = {}
        for w, v in words:
            if w == "G":
                g = round(v, 1)
                gi = int(g) if g == int(g) else g
                if gi in (0, 1, 2, 3):
                    self.motion = gi
                elif gi in (20, 21):
                    self.units = f"G{gi}"
                    blk.units = self.units
                elif gi == 90:
                    self.absolute = True
                elif gi == 91:
                    self.absolute = False
                if gi not in SUPPORTED_G:
                    blk.unsupported.append(f"G{v:g}")
            elif w == "M":
                m = int(v)
                if m == 3:
                    blk.spindle = 1
                elif m == 4:
                    blk.spindle = -1
                elif m == 5:
                    blk.spindle = 0
                elif m == 8:
                    blk.coolant = True
                elif m == 9:
                    blk.coolant = False
                elif m in (2, 30):
                    blk.end_program = True
                if m not in SUPPORTED_M:
                    blk.unsupported.append(f"M{m}")
            elif w == "F":
                self.feed = self._len(v)
            elif w == "S":
                blk.rpm = v
            elif w in "XYZ":
                axes["XYZ".index(w)] = self._len(v)
            elif w in "IJ":
                ij[w] = self._len(v)
            elif w in ("N", "T", "P", "R", "D", "H", "K", "Q", "L"):
                if w in ("R", "K", "Q", "L"):
                    blk.unsupported.append(w)
        if axes:
            start = tuple(self.pos)
            end = list(self.pos)
            for i, v in axes.items():
                end[i] = v if self.absolute else end[i] + v
            end = tuple(end)
            if self.motion == 0:
                blk.moves.append(Move("rapid", start, end))
            elif self.motion == 1:
                blk.moves.append(Move("feed", start, end, self.feed))
            else:
                pts = arc_points(start, end, ij.get("I", 0.0), ij.get("J", 0.0),
                                 cw=self.motion == 2)
                blk.moves.append(Move("arc", start, end, self.feed, pts))
            self.pos = list(end)
        return blk


def arc_points(start, end, i, j, cw: bool, seg_deg: float = 10.0) -> list:
    """XY arc (G17) about start+(I,J); Z interpolated linearly."""
    cx, cy = start[0] + i, start[1] + j
    r = math.hypot(start[0] - cx, start[1] - cy)
    if r < 1e-9:
        return [end]
    a0 = math.atan2(start[1] - cy, start[0] - cx)
    a1 = math.atan2(end[1] - cy, end[0] - cx)
    sweep = a1 - a0
    if cw and sweep >= 0:
        sweep -= 2 * math.pi
    elif not cw and sweep <= 0:
        sweep += 2 * math.pi
    n = max(2, int(abs(math.degrees(sweep)) / seg_deg) + 1)
    pts = []
    for k in range(1, n + 1):
        t = k / n
        a = a0 + sweep * t
        z = start[2] + (end[2] - start[2]) * t
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    pts[-1] = end
    return pts


def read_program(text: str, start=(0.0, 0.0, 0.0), units: str = "G20") -> list[Block]:
    rd = Reader(start, units)
    return [rd.read_line(n, line) for n, line in enumerate(text.splitlines(), 1)]


def path_polyline(blocks: list[Block]) -> list[tuple[str, list]]:
    """(kind, [points]) segments for a preview, work coordinates, inches."""
    out = []
    for b in blocks:
        for m in b.moves:
            pts = [m.start] + (m.points if m.kind == "arc" else [m.end])
            out.append((m.kind, pts))
    return out


def line_segments(blocks: list[Block]) -> list[tuple[str, list, int]]:
    """Like path_polyline, plus the 1-based source line of each move."""
    out = []
    for b in blocks:
        for m in b.moves:
            pts = [m.start] + (m.points if m.kind == "arc" else [m.end])
            out.append((m.kind, pts, b.line))
    return out


def detect_initial_units(text: str) -> Optional[str]:
    """G20/G21 if declared before the first motion word, else None
    (ambiguous: must be flagged before execution)."""
    for raw in text.splitlines():
        code = strip_comment(raw).upper()
        if not code:
            continue
        if re.search(r"G\s*0*20(?!\d)", code):
            return "G20"
        if re.search(r"G\s*0*21(?!\d)", code):
            return "G21"
        if re.search(r"[XYZ]\s*[-+.\d]", code):
            return None
    return None
