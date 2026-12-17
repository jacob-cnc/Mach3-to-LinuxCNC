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
4. spindle speed and direction with a spin-up dwell, manual coolant prompts;
5. XY rapid to the start point at clearance height, then a feed plunge to
   the start Z at the program's feed;
6. the program from the target line on. Inside a drilling cycle (G73/G81/
   G82/G83, Jacob 2026-12-17) the start point is the previous hole at the
   cycle's retract height, G98/G99 is restored, and the first resumed hole
   line gets the cycle's G code, Z, R, Q and P written in, so the restart
   can begin at any hole.

CAM pattern subroutines (machine/subroutines.py) can restart at a call line
or any top-level line, never inside the subroutine; definitions made before
the restart line are copied to the top of the resume file.

Anything that cannot be restored with confidence is refused, never guessed:
loops and other O-word flow, incremental distance mode, cutter
compensation, a canned cycle other than G73/G81/G82/G83, G92, inverse-time feed, G52, axis
positions never set absolutely, or a tool missing from the table.

The plan is shown to the operator for confirmation. It is not a substitute
for checking the part: a resume re-enters material at the programmed point.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from machine.program_subset import forward_problem
from machine.subroutines import flatten, has_owords, sub_definitions
from machine.constants import TRAVEL_IN
from machine.gcode_sim import _PAREN, _WORD, strip_comment
from machine.interface import WCS_NAMES

SPINUP_DWELL_S = 3.0
PLUNGE_CLEARANCE_IN = 0.100       # rapid to this far above the start Z, then feed
RETRACT_BELOW_TOP_IN = 0.010      # retract target below the Z max soft limit


CYCLE_NAMES = ("G73", "G81", "G82", "G83")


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
    mist: bool = False
    flood: bool = False
    tool: Optional[int] = None          # tool made current by M6
    selected: Optional[int] = None      # last T word
    tlo: Optional[str] = None           # G43/G49 if the program set it, else inherited
    length_register: Optional[int] = None  # None inherits the initial spindle tool
    comp: str = "G40"
    motion: str = "G0"
    retract: Optional[str] = None       # G98/G99 once the program sets it
    cycle: dict = field(default_factory=dict)   # sticky Z/R/Q/P of the active cycle
    pos: list = field(default_factory=lambda: [None, None, None])   # program units


@dataclass(frozen=True)
class ResumePlan:
    line: int                     # 1-based source line the resume starts at
    preamble: tuple               # G-code lines run before the source resumes
    body: tuple                   # source lines from ``line`` on
    summary: tuple                # operator-facing lines for the confirmation
    modal: Modal
    # CAM pattern subroutines defined before ``line``, copied verbatim to the
    # top of the resume file (they run nothing there), and their source lines.
    defs: tuple = ()
    def_source: tuple = ()

    @property
    def text(self) -> str:
        return "\n".join(self.defs + self.preamble + self.body) + "\n"

    @property
    def header_lines(self) -> int:
        """Lines before the first source line (definitions and preamble)."""
        return len(self.defs) + len(self.preamble)

    def source_line(self, resume_line: int) -> Optional[int]:
        """Source line for a 1-based line of the resume program (None in preamble).
        A line of a copied subroutine maps to its line in the source."""
        if 1 <= resume_line <= len(self.defs):
            return self.def_source[resume_line - 1]
        k = resume_line - self.header_lines
        return self.line + k - 1 if k >= 1 else None


def _fmt(v: float) -> str:
    # Round-trip parsed coordinates and feed without exponent notation.
    fixed = format(Decimal(str(v)), "f")
    return fixed.rstrip("0").rstrip(".") if "." in fixed else fixed


def _scan(rows: list, stop: int, upto: int, checkpoint=None) -> Modal:
    """Modal state after ``rows[:stop]`` ((source line, text) in run order);
    ``upto`` is the resume line, for messages."""
    m = Modal()
    for k, (n, raw) in enumerate(rows[:stop], 1):
        if checkpoint and k % 128 == 0:
            checkpoint()
        code = strip_comment(raw).upper()
        if not code:
            continue
        if code.lstrip().startswith("O") or " O" in f" {code}":
            raise ResumeError(f"line {n} uses O-word flow (subroutine or loop): "
                              "cannot map a resume point")
        words = [(k.upper(), float(v)) for k, v in _WORD.findall(code)]
        # Discard old coordinates before collecting this block's absolute
        # values. F may precede G20/G21 in the same block.
        for letter, value in words:
            if letter != "G":
                continue
            g = round(value, 1)
            name = f"G{g:g}"
            if g in (20, 21) and name != m.units:
                m.pos = [None, None, None]
                m.feed = None
            elif name in WCS_NAMES and name != m.wcs:
                m.pos = [None, None, None]
            elif g in (43, 49):
                # Even another G43 may select a different length register.
                m.pos[2] = None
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
                elif g in (98, 99):
                    m.retract = f"G{int(g)}"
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
                if mm in (2, 30):
                    raise ResumeError(f"line {upto} is after program end M{mm} on line {n}")
                if mm in (3, 4, 5):
                    m.spindle = f"M{mm}"
                elif mm == 7:
                    m.mist = True
                elif mm == 8:
                    m.flood = True
                elif mm == 9:
                    m.mist = m.flood = False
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
        cycle_block = m.motion in CYCLE_NAMES
        if cycle_block:
            for k, v in words:
                if k in ("R", "Q", "P"):
                    m.cycle[k] = v
            if 2 in axis_words:
                m.cycle["Z"] = axis_words[2]
        if axis_words and cycle_block:
            # A hole: XY as written, Z ends at the retract plane (G99: R;
            # G98: the higher of R and the Z before the hole).
            for a in (0, 1):
                if a in axis_words:
                    m.pos[a] = axis_words[a] if m.distance == "G90" else None
            r = m.cycle.get("R")
            if r is None or m.distance != "G90":
                m.pos[2] = None
            elif m.retract == "G99":
                m.pos[2] = r
            else:
                m.pos[2] = None if m.pos[2] is None else max(r, m.pos[2])
        elif axis_words:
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


def _restore_arc(body, motion, line, checkpoint):
    """Make only the first inherited arc or drilling cycle explicit, keeping
    source line mapping. ``motion`` is the words to write in front of the
    first axis word (e.g. "G2" or "G81 Z-0.25 R0.1")."""
    for index, raw in enumerate(body):
        if checkpoint and index % 128 == 0:
            checkpoint()
        # Mask comments in place so match offsets refer to the original line.
        code = _PAREN.sub(lambda match: " " * len(match.group()), raw).split(";", 1)[0]
        first = None
        ends_program = False
        for word in _WORD.finditer(code):
            letter = word[1].upper()
            if letter == "G" and float(word[2]) in (0, 1, 2, 3, 73, 80, 81, 82, 83):
                return None
            if letter == "M" and float(word[2]) in (2, 30):
                # Motion precedes stop even when M2/M30 appears first.
                ends_program = True
            if letter in "XYZIJ" and first is None:
                first = word.start()
        if first is not None:
            body[index] = raw[:first] + motion + " " + raw[first:]
            return line + index
        if ends_program:
            return None
    return None


def plan_resume(text: str, line: int, tools: dict, current_tool: int = 0,
                tlo_active: bool = False, *, checkpoint=None) -> ResumePlan:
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
    why = forward_problem(text, checkpoint=checkpoint)
    if why:
        raise ResumeError(why)
    defs, def_source = (), ()
    is_call = False
    if has_owords(text):
        # CAM pattern subroutines: restart at a call or a top-level line only.
        flat = flatten(text)
        if flat.problems:
            raise ResumeError("line {}: {}".format(*flat.problems[0]))
        for num, (a, b) in flat.subs.items():
            if a <= line <= b:
                raise ResumeError(f"line {line} is inside pattern subroutine o{num}: "
                                  "pick one of its call lines instead")
        is_call = line in flat.calls
        rows = list(zip(flat.source, flat.lines))
        stop = flat.first_index(line)
        if stop is None:
            raise ResumeError(f"line {line} does not run")
        for a, block in sub_definitions(text, line):
            defs += tuple(block)
            def_source += tuple(range(a, a + len(block)))
    else:
        rows, stop = list(enumerate(lines, 1)), line - 1
    m = _scan(rows, stop, line, checkpoint)
    if is_call and m.motion not in ("G0", "G1", "G80"):
        raise ResumeError(f"{m.motion} is still active at pattern call line {line}: "
                          "restart from an earlier line")
    if m.distance != "G90":
        raise ResumeError("incremental distance mode (G91) is active at that line")
    if m.comp != "G40":
        raise ResumeError(f"cutter compensation ({m.comp}) is active at that line")
    if m.motion not in ("G0", "G1", "G2", "G3", "G80") + CYCLE_NAMES:
        raise ResumeError(f"canned cycle {m.motion} is active at that line")
    if m.motion in CYCLE_NAMES and (m.retract is None or "Z" not in m.cycle
                                    or "R" not in m.cycle):
        raise ResumeError(f"{m.motion} is active without a known G98/G99, Z and R")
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
    approach = float(Decimal(str(z)) + Decimal(str(PLUNGE_CLEARANCE_IN)) * Decimal(str(k)))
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
    pre.append(f"{m.wcs} {m.plane} {m.units} G90" + (f" {m.retract}" if m.retract else ""))
    if m.spindle == "M3" and m.rpm:
        pre.append(f"S{_fmt(m.rpm)} {m.spindle}")
        pre.append(f"G4 P{_fmt(SPINUP_DWELL_S)}")
    # The mill profile leaves both pump outputs unbound. Clear any prior
    # program requests, then restore each independent prompt on its own line.
    prompts = [code for code, active in (("M7", m.mist), ("M8", m.flood)) if active]
    pre.extend(["M9", *prompts])
    pre.append(f"G0 X{_fmt(x)} Y{_fmt(y)}")
    pre.append(f"G0 Z{_fmt(approach)}")
    pre.append(f"G1 Z{_fmt(z)} F{_fmt(feed)}")
    body = lines[line - 1:]
    arc_line = None
    if m.motion == "G0":
        pre.append(m.motion)
    elif m.motion in ("G2", "G3"):
        arc_line = _restore_arc(body, m.motion, line, checkpoint)
    elif m.motion in CYCLE_NAMES:
        words = [m.motion] + [f"{k}{_fmt(m.cycle[k])}" for k in ("Z", "R", "Q", "P")
                              if k in m.cycle and (k != "Q" or m.motion in ("G73", "G83"))
                              and (k != "P" or m.motion == "G82")]
        arc_line = _restore_arc(body, " ".join(words), line, checkpoint)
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
        f"Coolant (manual pumps) — {' and '.join(prompts) or 'no request'}",
        f"Rapid to X{_fmt(x)} Y{_fmt(y)} {u}, rapid to Z{_fmt(approach)}, "
        f"feed down to Z{_fmt(z)} at F{_fmt(feed)}",
        "Then the program continues from that line.",
    )
    if arc_line is not None:
        what = f"{m.motion} drilling cycle" if m.motion in CYCLE_NAMES else m.motion
        summary += (f"Restore inherited {what} on source line {arc_line}.",)
    if defs:
        summary += (f"Pattern subroutine definitions (source lines {def_source[0]}-"
                    f"{def_source[-1]}) are copied to the top of the resume file.",)
    return ResumePlan(line, tuple(pre), tuple(body), summary, m, defs, def_source)
