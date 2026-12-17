"""Minimal G-code reader for the offline mock and the editor preview.

This is NOT the LinuxCNC interpreter and must never be used to qualify a
program. It understands enough to animate the mock and draw a rough preview:
G0/G1/G2/G3 (arcs drawn as segments), the drilling cycles G73/G81/G82/G83
with G98/G99 (expanded into moves as LinuxCNC does, G17 and G90 only),
G4 dwell, G20/G21, G90/G91, G53
machine-coordinate moves, G54-G59.3, G43 H/G49, F, S, M3/M4/M5, M8/M9,
M2/M30, T/M6 and comments. Anything else is reported as unsupported so
the operator sees the limitation. In SIM mode LinuxCNC's own interpreter is
authoritative.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Optional

from machine.program_subset import block_units
from machine.units import MM_PER_INCH

_WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
_PAREN = re.compile(r"\([^)]*\)")

SUPPORTED_G = {0, 1, 2, 3, 4, 17, 20, 21, 40, 43, 49, 53, 54, 55, 56, 57, 58, 59,
               59.1, 59.2, 59.3, 73, 80, 81, 82, 83, 90, 91, 91.1, 94, 98, 99}
CYCLES = (73, 81, 82, 83)
# LinuxCNC rs274ngc (interp_cycles.cc): G73 backs off this far after each
# peck; G83 rapids back down to this far above the previous depth.
CYCLE_DELTA_IN = 0.010
WCS_CODES = (54, 55, 56, 57, 58, 59, 59.1, 59.2, 59.3)
SUPPORTED_M = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 30}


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
    coolant: Optional[bool] = None    # flood: M8 True, M9 False
    mist: Optional[bool] = None       # M7 True, M9 False
    units: Optional[str] = None     # "G20"/"G21" when changed
    end_program: bool = False
    unsupported: list = field(default_factory=list)
    dwell_s: Optional[float] = None
    cycle: Optional[int] = None       # 73/81/82/83 when this block drills a hole
    cycle_dwell_s: Optional[float] = None   # G82 dwell at the bottom (not a G4 block dwell)
    wcs_index: Optional[int] = None   # 0..8 when G54..G59.3 selects a system
    tlo_tool: Optional[int] = None    # G43: tool whose length applies; 0 = G49
    tool_change: Optional[int] = None  # M6: the selected T number


def strip_comment(line: str) -> str:
    line = _PAREN.sub(" ", line)
    return line.split(";", 1)[0].strip()


class Reader:
    """Stateful reader. Positions are work coordinates in inches.

    ``offset`` is the effective machine-to-work offset (inches) used for G53
    words. ``modal_hook`` lets the caller apply a G54..G59.3 or G43/G49 change
    before the block's motion is computed: it receives the Block and returns
    the new effective offset, and the reader re-bases its position on it.
    Without a hook those words are recorded on the Block and nothing moves.
    """

    def __init__(self, start=(0.0, 0.0, 0.0), units: str = "G20",
                 offset=(0.0, 0.0, 0.0), modal_hook=None) -> None:
        self.pos = list(start)
        self.units = units
        self.absolute = True
        self.motion = 0
        self.feed = 0.0            # in/min
        self.offset = list(offset)
        self.modal_hook = modal_hook
        self.tool_select = 0
        self.plane = 17
        self.retract = 98          # G98 back to the start Z (or R), G99 to R
        # Sticky cycle words (program-unit values converted to inches).
        self.cyc = {"Z": None, "R": None, "Q": None, "P": None}

    def _len(self, v: float) -> float:
        return v / MM_PER_INCH if self.units == "G21" else v

    def read_line(self, line_no: int, raw: str, *, hold_change_from: Optional[int] = None) -> Block:
        blk = Block(line_no, raw.rstrip("\n"))
        code = strip_comment(raw)
        if not code or code.startswith("%"):
            return blk
        _, issue = block_units(code)
        if issue:
            blk.unsupported.append(issue)
            return blk
        words = [(w.upper(), float(v)) for w, v in _WORD.findall(code)]
        # During mock execution, leave the reader and modal hook untouched
        # until the selected tool is confirmed. Preview reads remain immediate.
        if hold_change_from is not None and any(w == "M" and v == 6 for w, v in words):
            selected = next((int(v) for w, v in reversed(words) if w == "T"), self.tool_select)
            if selected != hold_change_from:
                blk.tool_change = selected
                return blk
        axes: dict = {}
        ij: dict = {}
        duplicate_center = False
        motion_words = 0
        machine = False
        dwell = g43 = False
        h_word = None
        p_word = None
        cycle_words: dict = {}
        # Resolve block units before converting any coordinates, centers or feed.
        for w, v in words:
            if w == "G" and round(v, 1) in (20, 21):
                self.units = f"G{int(round(v, 1))}"
                blk.units = self.units
        for w, v in words:
            if w == "G":
                g = round(v, 1)
                gi = int(g) if g == int(g) else g
                if gi in (0, 1, 2, 3) or gi in CYCLES:
                    motion_words += 1
                    self.motion = gi
                elif gi == 80:
                    motion_words += 1
                    self.motion = None
                elif gi == 4:
                    dwell = True
                elif gi == 53:
                    machine = True
                elif gi in WCS_CODES:
                    blk.wcs_index = WCS_CODES.index(gi)
                elif gi == 43:
                    g43 = True
                elif gi == 49:
                    blk.tlo_tool = 0
                elif gi in (98, 99):
                    self.retract = gi
                elif gi in (17, 18, 19):
                    self.plane = gi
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
                elif m == 7:
                    blk.mist = True
                elif m == 8:
                    blk.coolant = True
                elif m == 9:
                    blk.coolant = False
                    blk.mist = False
                elif m in (2, 30):
                    blk.end_program = True
                elif m == 6:
                    blk.tool_change = self.tool_select
                if m not in SUPPORTED_M:
                    blk.unsupported.append(f"M{m}")
            elif w == "F":
                self.feed = self._len(v)
            elif w == "S":
                blk.rpm = v
            elif w in "XYZ":
                axes["XYZ".index(w)] = self._len(v)
            elif w in "IJ":
                if w in ij:
                    duplicate_center = True
                ij[w] = self._len(v)
            elif w == "T":
                self.tool_select = int(v)
            elif w == "H":
                h_word = int(v)
            elif w == "P":
                p_word = v
            elif w in ("R", "Q"):
                cycle_words[w] = self._len(v)
            elif w in ("N", "D", "K", "L"):
                if w in ("K", "L"):
                    blk.unsupported.append(w)
        if blk.tool_change is not None:      # T on the same line as M6
            blk.tool_change = self.tool_select
        if g43:
            # G43 without H uses the tool in the spindle (caller resolves -1).
            blk.tlo_tool = h_word if h_word is not None else -1
        if dwell:
            blk.dwell_s = max(p_word or 0.0, 0.0)
        if self.motion in CYCLES:
            return self._cycle(blk, axes, cycle_words, p_word, ij, motion_words, machine, dwell)
        if cycle_words:
            blk.unsupported.append("R/Q outside a drilling cycle")
        if (blk.wcs_index is not None or blk.tlo_tool is not None) and self.modal_hook:
            new = list(self.modal_hook(blk))
            self.pos = [p + o - n for p, o, n in zip(self.pos, self.offset, new)]
            self.offset = new
        if machine and not axes:
            machine = False
        if axes and dwell:
            blk.unsupported.append("axis words with G4")
            axes = {}
        if motion_words > 1:
            blk.unsupported.append("conflicting motion words")
            return blk
        if axes and self.motion is None:
            blk.unsupported.append("motion cancelled by G80")
            return blk
        if ij and self.motion not in (2, 3):
            blk.unsupported.append("I/J outside G2/G3")
            return blk
        if duplicate_center:
            blk.unsupported.append("duplicate arc centre word")
            return blk
        if self.motion in (2, 3) and (axes or ij) and not any(ij.values()):
            blk.unsupported.append("arc needs a nonzero centre offset")
            return blk
        # A centre-only XY arc returns to its start, including modal repeats.
        circle = self.motion in (2, 3) and ij and not dwell
        if axes or circle:
            start = tuple(self.pos)
            end = list(self.pos)
            for i, v in axes.items():
                if machine:            # G53: absolute machine coordinates
                    end[i] = v - self.offset[i]
                else:
                    end[i] = v if self.absolute else end[i] + v
            end = tuple(end)
            if machine and self.motion not in (0, 1):
                blk.unsupported.append("G53 with an arc")
            elif self.motion == 0:
                blk.moves.append(Move("rapid", start, end))
            elif self.motion == 1:
                blk.moves.append(Move("feed", start, end, self.feed))
            else:
                pts = arc_points(start, end, ij.get("I", 0.0), ij.get("J", 0.0),
                                 cw=self.motion == 2)
                blk.moves.append(Move("arc", start, end, self.feed, pts))
            self.pos = list(end)
        return blk


    def _cycle(self, blk, axes, words, p_word, ij, motion_words, machine, dwell) -> Block:
        """One hole of G73/G81/G82/G83, expanded the way LinuxCNC does it (G17,
        G90): preliminary moves, the drilling, then the retract."""
        for k in ("R", "Q"):
            if k in words:
                self.cyc[k] = words[k]
        if 2 in axes:
            self.cyc["Z"] = axes[2]
        if p_word is not None:
            self.cyc["P"] = p_word
        problem = ""
        if motion_words > 1:
            problem = "conflicting motion words"
        elif not self.absolute:
            problem = "drilling cycle in G91 (incremental) is not drawn"
        elif self.plane != 17:
            problem = "drilling cycle outside G17"
        elif machine or dwell or ij:
            problem = "G53, G4 or I/J with a drilling cycle"
        elif self.cyc["Z"] is None or self.cyc["R"] is None:
            problem = "drilling cycle needs Z and R"
        elif self.motion in (73, 83) and not (self.cyc["Q"] or 0) > 0:
            problem = f"G{self.motion} needs a positive Q"
        elif self.cyc["R"] < self.cyc["Z"]:
            problem = "drilling cycle R is below its Z"
        if problem:
            blk.unsupported.append(problem)
            return blk
        if not axes:
            return blk                    # a cycle needs a position word to drill
        blk.cycle = self.motion
        x = axes.get(0, self.pos[0])
        y = axes.get(1, self.pos[1])
        z0 = self.pos[2]
        bottom, r = self.cyc["Z"], self.cyc["R"]
        clear = r if self.retract == 99 else max(r, z0)
        feed = self.feed
        here = list(self.pos)

        def go(kind, end):
            nonlocal here
            end = tuple(end)
            if any(abs(a - b) > 1e-12 for a, b in zip(here, end)):
                blk.moves.append(Move(kind, tuple(here), end, feed if kind == "feed" else 0.0))
            here = list(end)

        if here[2] < r:                                   # preliminary: up to R first
            go("rapid", (here[0], here[1], r))
        go("rapid", (x, y, here[2]))
        go("rapid", (x, y, r))
        delta = CYCLE_DELTA_IN
        if self.motion in (81, 82):
            go("feed", (x, y, bottom))
            if self.motion == 82:
                blk.cycle_dwell_s = max(self.cyc["P"] or 0.0, 0.0)
        else:
            q = self.cyc["Q"]
            depth = r
            while depth - q > bottom + 1e-12:
                depth -= q
                go("feed", (x, y, depth))
                if self.motion == 73:
                    go("rapid", (x, y, depth + delta))
                else:
                    go("rapid", (x, y, r))
                    go("rapid", (x, y, depth + delta))
            go("feed", (x, y, bottom))
        go("rapid", (x, y, clear))
        self.pos = here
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
    # atan2 can represent the negative X axis as either +pi or -pi.
    if sweep == 0:
        sweep = -math.tau if cw else math.tau
    n = max(2, int(abs(math.degrees(sweep)) / seg_deg) + 1)
    # A uniform chord mesh can miss the X/Y extrema between samples.
    # Insert only quadrants inside this directed sweep, interpolating Z
    # at the same fraction as the regular points.
    fractions = {k / n for k in range(1, n + 1)}
    for quadrant in range(4):
        delta = quadrant * math.pi / 2 - a0
        travel = (-delta if cw else delta) % math.tau
        t = travel / abs(sweep)
        if 0 < t < 1 and abs(t * n - round(t * n)) > 1e-12:
            fractions.add(t)
    pts = []
    for t in sorted(fractions):
        a = a0 + sweep * t
        z = start[2] + (end[2] - start[2]) * t
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    pts[-1] = end
    return pts


def numbered_lines(text: str) -> list:
    """(source line, literal line) in run order. CAM pattern subroutines are
    expanded (machine/subroutines.py); if they break its rules the lines are
    returned as written, so the reader flags the O-words as unsupported."""
    from machine.subroutines import flatten, has_owords
    if has_owords(text):
        flat = flatten(text)
        if not flat.problems:
            return list(zip(flat.source, flat.lines))
    return list(enumerate(text.splitlines(), 1))


def read_program(text: str, start=(0.0, 0.0, 0.0), units: str = "G20") -> list[Block]:
    rd = Reader(start, units)
    blocks = []
    for n, line in numbered_lines(text):
        block = rd.read_line(n, line)
        blocks.append(block)
        if block.end_program:
            break
    return blocks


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
        unit, issue = block_units(code)
        if issue or unit:
            return unit
        if re.search(r"[XYZIJ]\s*[-+.\d]", code):
            return None
    return None
