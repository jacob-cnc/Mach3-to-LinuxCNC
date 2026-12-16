"""Guided run-from-line for the mill: rebuild state, then continue.

``plan_resume`` replays the modal state of a program up to a target line and
returns a preamble that puts the machine back into that state before the
remaining lines run:

1. known state (G20 G90 G17 G40 G80 G94), retract to just below the top of
   Z travel in machine coordinates;
2. tool: M6 to the program's tool (operator prompt), then G43 or G49: the
   program's own setting, or the controller's current one if the program
   never sets it;
3. work system, plane, program units;
4. spindle speed and direction with a spin-up dwell, coolant;
5. XY rapid to the start point at clearance height, then a feed plunge to
   the start Z at the program's feed;
6. the program from the target line on.

Anything that cannot be restored with confidence is refused, never guessed:
subroutines, loops and other O-word flow, incremental distance mode, cutter
compensation, an active canned cycle, G92, inverse-time feed, G52, axis
positions never set absolutely, or a tool missing from the table.

The plan is shown to the operator for confirmation. It is not a substitute
for checking the part: a resume re-enters material at the programmed point.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from machine.program_subset import forward_problem
from machine.constants import TRAVEL_IN
from machine.gcode_sim import _WORD, strip_comment
from machine.interface import WCS_NAMES

SPINUP_DWELL_S = 3.0
PLUNGE_CLEARANCE_IN = 0.100       # rapid to this far above the start Z, then feed
RETRACT_BELOW_TOP_IN = 0.010      # retract target below the Z max soft limit


class ResumeError(ValueError):
    pass


@dataclass
class Modal:
    units: str = "G20"
    distance: str = "G90"
    plane: str = "G17"
    wcs: str = "G54"
    feed_mode: str = "G94"
    feed: Optional[float] = None
    rpm: Optional[float] = None
    spindle: str = "M5"
    coolant: str = "M9"
    tool: Optional[int] = None          # tool made current by M6
    selected: Optional[int] = None      # last T word
    tlo: Optional[str] = None           # G43/G49 if the program set it, else inherited
    length_register: Optional[int] = None  # None inherits the initial spindle tool
    comp: str = "G40"
    motion: str = "G0"
    pos: list = field(default_factory=lambda: [None, None, None])   # program units


@dataclass(frozen=True)
class ResumePlan:
    line: int                     # 1-based source line the resume starts at
    preamble: tuple               # G-code lines run before the source resumes
    body: tuple                   # source lines from ``line`` on
    summary: tuple                # operator-facing lines for the confirmation
    modal: Modal

    @property
    def text(self) -> str:
        return "\n".join(self.preamble + self.body) + "\n"

    def source_line(self, resume_line: int) -> Optional[int]:
        """Source line for a 1-based line of the resume program (None in preamble)."""
        k = resume_line - len(self.preamble)
        return self.line + k - 1 if k >= 1 else None


def _fmt(v: float) -> str:
    return f"{v:.4f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v)}"


def _scan(lines: list[str], upto: int) -> Modal:
    m = Modal()
    for n, raw in enumerate(lines[:upto - 1], 1):
        code = strip_comment(raw).upper()
        if not code:
            continue
        if code.lstrip().startswith("O") or " O" in f" {code}":
            raise ResumeError(f"line {n} uses O-word flow (subroutine or loop): "
                              "cannot map a resume point")
        words = [(k.upper(), float(v)) for k, v in _WORD.findall(code)]
        axis_words = {}
        for k, v in words:
            if k == "G":
                g = round(v, 1)
                if g in (20, 21):
                    m.units = f"G{int(g)}"
                elif g in (90, 91):
                    m.distance = f"G{int(g)}"
                elif g in (17, 18, 19):
                    m.plane = f"G{int(g)}"
                elif g in (93, 94, 95):
                    m.feed_mode = f"G{int(g)}"
                elif g == 40:
                    m.comp = "G40"
                elif g in (41, 41.1, 42, 42.1):
                    m.comp = f"G{g:g}"
                elif g == 43:
                    m.tlo = "G43"
                elif g == 49:
                    m.tlo = "G49"
                elif g in (0, 1, 2, 3) or 73 <= g <= 89:
                    m.motion = f"G{g:g}"
                elif g == 80:
                    m.motion = "G80"
                elif f"G{g:g}" in WCS_NAMES:
                    m.wcs = f"G{g:g}"
                elif g in (92, 92.1, 92.2, 92.3):
                    if g == 92:
                        raise ResumeError(f"line {n} uses G92: offsets cannot be replayed")
                elif g == 52:
                    raise ResumeError(f"line {n} uses G52: local offsets cannot be replayed")
                elif g == 53:
                    pass
            elif k == "M":
                mm = int(v)
                if mm in (3, 4, 5):
                    m.spindle = f"M{mm}"
                elif mm in (7, 8, 9):
                    m.coolant = f"M{mm}"
                elif mm == 6:
                    # LinuxCNC applies T before M6 even when M6 is written first.
                    # The SIM profile stops the spindle on M6. A spindle
                    # command in this block executes after the tool change.
                    m.spindle = next((f"M{int(code)}" for letter, code in words
                                      if letter == "M" and code in (3, 4, 5)), "M5")
                    m.tool = next((int(t) for letter, t in words if letter == "T"), m.selected)
                elif mm in (98, 99):
                    raise ResumeError(f"line {n} calls a subprogram (M{mm})")
            elif k == "T":
                m.selected = int(v)
            elif k == "S":
                m.rpm = v
            elif k == "F":
                m.feed = v
            elif k in "XYZ":
                axis_words["XYZ".index(k)] = v
        # M6 alone leaves the prior register active. Resolve implicit G43
        # only after processing the entire block, including a same-block M6.
        if ("G", 43) in words:
            m.length_register = next((int(h) for letter, h in words if letter == "H"), m.tool)
        if axis_words:
            if any(k == "G" and round(v, 1) == 53 for k, v in words):
                # Machine-coordinate move: the program position is unknown afterwards.
                for a in axis_words:
                    m.pos[a] = None
            elif m.distance == "G91":
                for a, v in axis_words.items():
                    m.pos[a] = None if m.pos[a] is None else m.pos[a] + v
            else:
                for a, v in axis_words.items():
                    m.pos[a] = v
    return m


def plan_resume(text: str, line: int, tools: dict, current_tool: int = 0,
                tlo_active: bool = False) -> ResumePlan:
    """Plan a resume at 1-based ``line``. ``tools`` maps tool number -> entry.

    ``tlo_active`` is whether tool length compensation is on in the
    controller now. A program that never sets G43/G49 inherits that state, so
    the resume does too.
    """
    lines = text.splitlines()
    if not 1 < line <= len(lines):
        raise ResumeError(f"line must be 2-{len(lines)}")
    if not strip_comment(lines[line - 1]).strip():
        raise ResumeError(f"line {line} has no G-code: pick a line with a block")
    why = forward_problem(text)
    if why:
        raise ResumeError(why)
    m = _scan(lines, line)
    if m.distance != "G90":
        raise ResumeError("incremental distance mode (G91) is active at that line")
    if m.comp != "G40":
        raise ResumeError(f"cutter compensation ({m.comp}) is active at that line")
    if m.motion not in ("G0", "G1", "G2", "G3", "G80"):
        raise ResumeError(f"canned cycle {m.motion} is active at that line")
    if m.feed_mode != "G94":
        raise ResumeError(f"feed mode {m.feed_mode} cannot be resumed (G94 only)")
    missing = [a for a, p in zip("XYZ", m.pos) if p is None]
    if missing:
        raise ResumeError(f"{', '.join(missing)} not set by an absolute move before line {line}")
    tool = m.tool if m.tool is not None else (current_tool or None)
    if tool is None:
        raise ResumeError("no tool is selected before that line and none is in the spindle")
    if tool not in tools:
        raise ResumeError(f"T{tool} is not in the tool table")
    pending = m.selected if m.selected != tool else None
    if pending and pending not in tools:
        raise ResumeError(f"pending T{pending} is not in the tool table")
    feed = m.feed
    if feed is None or feed <= 0:
        raise ResumeError("no feed rate is set before that line")

    x, y, z = m.pos
    k = 25.4 if m.units == "G21" else 1.0                  # program units per inch
    clear = PLUNGE_CLEARANCE_IN * k
    # Just below the top of travel: retracting exactly onto the limit lets a
    # later G43 change round the next move 1e-16 in past it (seen in SIM).
    z_top_in = TRAVEL_IN[2][1] - RETRACT_BELOW_TOP_IN
    tlo = m.tlo or ("G43" if tlo_active else "G49")
    if tlo == "G43":
        register = current_tool if m.length_register is None else m.length_register
        if not register or register != tool:
            raise ResumeError(f"active length register H{register} does not match T{tool}")
    pre = [f"(resume at line {line}: preamble generated by the mill GUI)",
           "G20 G90 G17 G40 G80 G94",
           f"G53 G0 Z{_fmt(z_top_in)}"]
    if tool != current_tool:
        pre.append(f"T{tool} M6")
    pre.append(f"G43 H{tool}" if tlo == "G43" else "G49")
    if pending is not None:
        # A later bare M6 must still refer to the original selection.
        pre.append(f"T{pending}")
    pre.append(f"{m.wcs} {m.plane} {m.units} G90")
    if m.spindle == "M3" and m.rpm:
        pre.append(f"S{_fmt(m.rpm)} {m.spindle}")
        pre.append(f"G4 P{_fmt(SPINUP_DWELL_S)}")
    if m.coolant in ("M7", "M8"):
        pre.append(m.coolant)
    pre.append(f"G0 X{_fmt(x)} Y{_fmt(y)}")
    pre.append(f"G0 Z{_fmt(z + clear)}")
    pre.append(f"G1 Z{_fmt(z)} F{_fmt(feed)}")
    if m.motion in ("G0", "G2", "G3"):
        pre.append(m.motion)                       # restore the modal motion mode
    u = "mm" if m.units == "G21" else "in"
    summary = (
        f"Resume at line {line}: {lines[line - 1].strip()}",
        f"Retract Z to machine {_fmt(z_top_in)} in, then "
        + (f"tool change to T{tool} (you confirm)" if tool != current_tool
           else f"keep T{tool}")
        + (", length compensation G43" if tlo == "G43" else ", no length compensation (G49)")
        + ("" if m.tlo else " (as active now: the program does not set it)")
        + (f", preselect T{pending} without changing tools" if pending is not None else ""),
        f"{m.wcs}, {m.plane}, {m.units}, absolute",
        (f"Spindle {m.spindle} at {_fmt(m.rpm)} rpm, {_fmt(SPINUP_DWELL_S)} s spin-up"
         if m.spindle == "M3" and m.rpm else "Spindle stays off (program had it off)"),
        f"Rapid to X{_fmt(x)} Y{_fmt(y)} {u}, rapid to Z{_fmt(z + clear)}, "
        f"feed down to Z{_fmt(z)} at F{_fmt(feed)}",
        "Then the program continues from that line.",
    )
    return ResumePlan(line, tuple(pre), tuple(lines[line - 1:]), summary, m)
