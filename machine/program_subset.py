"""Initial SIM program subset (docs/program-handoff.md, Codex, P4.7 proposal).

A program must pass BOTH the LinuxCNC interpreter (machine/program_check.py)
and this subset scan before a fresh Start in SIM. The scan is deliberately
narrow and literal: anything outside the table is reported, with the first
failing source line and the reason.

Accepted (summary of the table):
  setup     explicit G20/G21, G17, G90, G94 and a work system G54-G59.3
            before the first motion; G40, G49, G80 cancellations
  geometry  literal X/Y/Z G0/G1, positive F before the first feed move;
            G2/G3 in G17 with I/J (G91.1 arc centres), known start, Z on the
            arc for a single-turn helix (no P)
  machine   G53 G0 Z only (the retract before a tool change); G4 P dwell
  drilling  G81, G82 (P dwell), G73 and G83 (Q peck) in G17/G90 after an
            explicit G98 or G99 (Jacob, 2026-12-17: native cycles). The block
            that starts a cycle carries X and/or Y, Z, R >= Z and F; later
            holes are lines of X/Y words only; G80 or G0/G1/G2/G3 ends it
  tools     T and M6; G43 with H matching the selected and loaded tool, tool in table
  patterns  CAM pattern subroutines only: oN sub/endsub (N >= 100) with
            X[#1+n] / Y[#2+n] inside, oN call [dx] [dy] (Jacob 2026-12-17,
            CAM Q8; machine/subroutines.py). Scanned as the expanded motion.
  program   comments (incl. (MSG, ...) and ; comments), N numbers, literal
            values, M3 with positive S, M5, M0/M1 stops, M2/M30;
            M7/M8/M9 (manual prompts only)
The CAM target list is Q3 in Conversational-Mill agent-sync/claude-cam.md
(2026-12-17, pending Jacob/Codex confirmation).
Everything else is excluded: unit changes after motion, coordinate writes,
incremental motion, radius arcs, multi-turn arcs and helices, G18/G19, other cycles (boring, tapping, L repeats), probing, rotary axes, other expressions and parameters,
other O-word flow, external files, remaps, unknown words and I/O.

Guided restart files (machine/resume.py) are scanned with ``restart=True``:
the generated preamble (lines before the first source line) uses the same
rules (G53 G0 Z, G4 P and G49 are now allowed everywhere). That allowance is Claude's proposal for the separate
restart decision the contract asks for, recorded in the handoff.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from machine.subroutines import flatten, has_owords

_WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
_PAREN = re.compile(r"\([^)]*\)")

WCS_G = (54, 55, 56, 57, 58, 59, 59.1, 59.2, 59.3)
SETUP_REQUIRED = ("G20|G21", "G17", "G90", "G94", "G54-G59.3")
ALLOWED_G = {0, 1, 2, 3, 4, 17, 20, 21, 40, 43, 49, 53, 73, 80, 81, 82, 83, 90, 91.1, 94,
             98, 99} | set(WCS_G)
CYCLES = (73, 81, 82, 83)
ALLOWED_M = {0, 1, 2, 3, 5, 6, 7, 8, 9, 30}
RESTART_EXTRA_G = {4, 53}


@dataclass
class SubsetResult:
    ok: bool
    line: Optional[int] = None
    reason: str = ""
    problems: list = field(default_factory=list)   # (line, reason), all of them

    def summary(self) -> str:
        if self.ok:
            return "Inside the accepted SIM subset"
        return f"Outside the accepted subset, line {self.line}: {self.reason}" if self.line \
            else f"Outside the accepted subset: {self.reason}"


def _code(raw: str) -> str:
    return _PAREN.sub(" ", raw).split(";", 1)[0].strip()


def spindle_problem(direction: int, rpm: float) -> str:
    if direction not in (0, 1):
        return "forward spindle only"
    if direction and (not math.isfinite(rpm) or rpm <= 0):
        return "forward spindle needs a positive finite speed"
    return ""


def block_units(code: str) -> tuple[Optional[str], str]:
    """Read literal block units without rounding a different G code to G20/G21."""
    unit = None
    for letter, token in _WORD.findall(code):
        if letter.upper() != "G":
            continue
        value = Decimal(token)
        if value in (20, 21):
            if unit:
                return None, "multiple G20/G21 unit words"
            unit = f"G{int(value)}"
        elif 20 < value < 22 or round(float(value), 1) in (20, 21):
            return None, "invalid G20/G21 unit word"
    return unit, ""


def forward_problem(text: str, *, checkpoint=None) -> str:
    """Additional direction screen for literal MDI, mock runs and resume.

    This is not a full interpreter or an alternative to the SIM program gate.
    """
    if has_owords(text):
        flat = flatten(text)
        if flat.problems:
            n, why = min(flat.problems, key=lambda p: p[0])
            return f"line {n}: {why}"
        rows = zip(flat.source, flat.lines)
    else:
        rows = enumerate(text.splitlines(), 1)
    for k, (n, raw) in enumerate(rows, 1):
        if checkpoint and k % 128 == 0:
            checkpoint()
        code = "".join(_code(raw).upper().split())
        if not code or code == "%":
            continue
        prefix = f"line {n}: forward spindle only"
        if "O" in code:
            return prefix + " (O-word calls unavailable)"
        if any(c in code for c in "#[]<>"):
            return prefix + " (literal commands required)"
        if "".join(m.group() for m in _WORD.finditer(code)) != code:
            return prefix + " (unrecognized text)"
        _, issue = block_units(code)
        if issue:
            return f"line {n}: {issue}"
        for letter, value in _WORD.findall(code):
            number = float(value)
            if not math.isfinite(number):
                return prefix + " (nonfinite number)"
            if letter == "M" and number not in ALLOWED_M and number not in (0, 1):
                return prefix + f" (M{value} unavailable)"
            if letter == "S" and number < 0:
                return prefix + " (negative speed)"
            if letter == "G" and round(number, 1) in (33.1, 74, 84):
                return prefix + " (tapping unavailable)"
    return ""


def _cycle_problems(words, gs, motion, cycle, retract_mode, plane, feed, known, axes) -> list:
    """Why a block in drilling-cycle mode is outside the subset."""
    out = []
    cycle = int(cycle)
    vals = {w: v for w, v in words}
    letters = {w for w, _ in words}
    if motion:                                    # the block that starts the cycle
        if retract_mode is None:
            out.append("drilling cycle needs an explicit G98 or G99 first")
        if plane != "G17":
            out.append("drilling cycles only in G17")
        for need in ("Z", "R"):
            if need not in letters:
                out.append(f"G{cycle} needs {need} on the block that starts it")
        if "X" not in axes and "Y" not in axes:
            out.append(f"G{cycle} needs X or Y on the block that starts it")
        if "Z" in vals and "R" in vals and vals["R"] < vals["Z"]:
            out.append("drilling cycle R is below its Z")
        if cycle in (73, 83) and not vals.get("Q", 0) > 0:
            out.append(f"G{cycle} needs a positive Q")
        if cycle in (81, 82) and "Q" in letters:
            out.append(f"Q word with G{cycle}")
        if cycle == 82 and not vals.get("P", -1) >= 0:
            out.append("G82 needs a dwell P of 0 or more")
        if feed <= 0:
            out.append("drilling cycle without a positive F")
        extra = letters - set("GXYZRQPFN")
        if extra:
            out.append("drilling cycle block carries " + ", ".join(sorted(extra)))
        others = [g for g in gs if g not in CYCLES and g not in (98, 99, 17, 90)]
        if others:
            out.append("drilling cycle block carries " + ", ".join(f"G{g:g}" for g in others))
    else:                                         # another hole of the active cycle
        if gs or letters - set("XYN"):
            out.append("lines inside a drilling cycle carry only X/Y (end it with G80 first)")
    if axes and not ((known[0] or "X" in axes) and (known[1] or "Y" in axes)):
        out.append("drilling cycle position is not known in X and Y")
    return out


def scan(text: str, tools: Optional[set] = None, restart_preamble_lines: int = 0,
         spindle_tool: Optional[int] = None, *, checkpoint=None) -> SubsetResult:
    """``tools``: tool numbers in the controller table (None = not checked).
    ``restart_preamble_lines``: the first N lines are a generated restart
    preamble and may use G53 G0 Z, G4 P and G49 (see module docstring).
    ``spindle_tool``: the tool in the spindle. Only a restart file uses it: its
    preamble re-applies G43 for the tool already in the spindle (no T word),
    so that tool counts as selected. A fresh program must select its tool."""
    problems: list = []

    def bad(n, why):
        problems.append((n, why))

    seen_setup: set = set()
    units: Optional[str] = None
    moved = False
    feed = 0.0
    rpm = 0.0
    tool_sel: Optional[int] = None
    if restart_preamble_lines and spindle_tool:
        tool_sel = spindle_tool
    # T only selects. M6 changes the modeled spindle, including T0 unload.
    loaded_tool = tool_sel
    known = [False, False, False]
    plane = "G17"
    modal = None                 # last motion mode G0/G1/G2/G3 or a cycle
    retract_mode = None          # G98/G99 once set
    any_code = False
    if has_owords(text):
        # CAM pattern subroutines (machine/subroutines.py): scan the motion
        # LinuxCNC runs, each line reported at its source line.
        flat = flatten(text)
        problems.extend(flat.problems)
        rows = zip(flat.source, flat.lines, flat.in_call)
    else:
        rows = ((n, raw, None) for n, raw in enumerate(text.splitlines(), 1))
    for k, (n, raw, in_call) in enumerate(rows, 1):
        if checkpoint and k % 128 == 0:
            checkpoint()
        stripped = raw.strip()
        if stripped == "%":
            continue
        if "(" in raw and ")" not in raw[raw.index("("):]:
            bad(n, "unclosed comment")
            continue
        code = _code(raw)
        if not code:
            continue
        any_code = True
        pre = n <= restart_preamble_lines and not in_call
        if re.search(r"[#\[\]<>]", code):
            bad(n, "parameters or expressions")
            continue
        if re.match(r"(?i)^(N\s*\d+\s*)?O", code):
            bad(n, "O-word control flow or subroutine")
            continue
        consumed = "".join(m.group(0) for m in _WORD.finditer(code))
        if re.sub(r"\s", "", consumed).upper() != re.sub(r"\s", "", code).upper():
            bad(n, "unrecognized text")
            continue
        _, issue = block_units(code)
        if issue:
            bad(n, issue)
            continue
        words = [(w.upper(), float(v)) for w, v in _WORD.findall(code)]
        if any(not math.isfinite(v) for _, v in words):
            bad(n, "nonfinite numeric word")
            continue
        if any(w == "M" and not v.is_integer() for w, v in words):
            bad(n, "fractional M code")
            continue
        letters = [w for w, _ in words]
        if any(letters.count(w) > 1 for w in ("T", "H")):
            bad(n, "duplicate T or H word")
            continue
        if any(w in ("T", "H") and (v < 0 or not v.is_integer()) for w, v in words):
            bad(n, "T and H require nonnegative integer tool numbers")
            continue
        gs = [round(v, 1) for w, v in words if w == "G"]
        ms = [int(v) for w, v in words if w == "M"]
        axes = {w for w in letters if w in "XYZ"}
        line_bad = False
        for g in gs:
            gi = int(g) if g == int(g) else g
            allowed = ALLOWED_G | (RESTART_EXTRA_G if pre else set())
            if gi not in allowed:
                bad(n, f"G{g:g} is outside the subset")
                line_bad = True
        for m in ms:
            if m not in ALLOWED_M:
                bad(n, f"M{m} is outside the subset")
                line_bad = True
        for w, v in words:
            if w in "ABCUVW":
                bad(n, f"rotary or extra axis word {w}")
                line_bad = True
            elif w in "KL":
                bad(n, f"{w} word (helices, cycle repeats and loops are excluded)")
                line_bad = True
            elif w in "RQ" and not any(g in CYCLES for g in gs):
                bad(n, f"{w} word outside a drilling cycle block (radius arcs are excluded)")
                line_bad = True
            elif w == "P" and 4 not in gs and 82 not in gs:
                bad(n, "P word outside G4 or G82 (multi-turn arcs are excluded)")
                line_bad = True
            elif w == "P" and v < 0:
                bad(n, "negative dwell P")
                line_bad = True
            elif w == "D":
                bad(n, "D word (cutter compensation is excluded)")
                line_bad = True
            elif w == "E":
                bad(n, "E word")
                line_bad = True
        if line_bad:
            continue
        # Modal bookkeeping in line order.
        for g in gs:
            if g in (20, 21):
                u = f"G{int(g)}"
                if moved and units and u != units:
                    bad(n, "unit change after motion")
                units = u
                seen_setup.add("G20|G21")
            elif g in (17, 90, 94):
                seen_setup.add(f"G{int(g)}")
            elif g in WCS_G:
                seen_setup.add("G54-G59.3")
            if g in (17, 18, 19):
                plane = f"G{int(g)}"
            if g in (98, 99):
                retract_mode = int(g)
        for w, v in words:
            if w == "F":
                if v <= 0:
                    bad(n, "feed must be positive")
                feed = v
            elif w == "S":
                if v < 0:
                    bad(n, "negative spindle speed")
                rpm = v
            elif w == "T":
                tool_sel = int(v)
                if tools is not None and tool_sel not in tools and tool_sel != 0:
                    bad(n, f"T{tool_sel} is not in the tool table")
        if 3 in ms and rpm <= 0:
            bad(n, "M3 needs a positive S first")
        if 6 in ms:
            if tool_sel is None:
                bad(n, "M6 without a selected tool")
            loaded_tool = tool_sel
        if 43 in gs:
            h = [int(v) for w, v in words if w == "H"]
            if not h:
                bad(n, "G43 needs an explicit H")
            elif tool_sel is None or h[0] != tool_sel:
                bad(n, f"G43 H{h[0]} does not match the selected tool")
            elif not loaded_tool or h[0] != loaded_tool:
                bad(n, f"G43 H{h[0]} needs a matching nonzero tool loaded by M6")
            elif tools is not None and h[0] not in tools:
                bad(n, f"H{h[0]} is not in the tool table")
        elif "H" in letters:
            bad(n, "H word without G43")
        motion = [g for g in gs if g in (0, 1, 2, 3) or g in CYCLES]
        if len(motion) + gs.count(80) > 1:
            bad(n, "conflicting motion words")
        if 80 in gs:
            modal = None
        if motion:
            modal = motion[-1]
        if modal in CYCLES:
            for why in _cycle_problems(words, gs, motion, modal, retract_mode, plane,
                                       feed, known, axes):
                bad(n, why)
            if axes:
                if not moved:
                    missing = [r for r in SETUP_REQUIRED if r not in seen_setup]
                    if missing:
                        bad(n, "before the first move the program must set "
                               + ", ".join(m.replace("|", " or ") for m in missing))
                moved = True
                known[:] = [known[0] or "X" in axes, known[1] or "Y" in axes, True]
            continue
        centers = [(w, v) for w, v in words if w in ("I", "J")]
        if centers:
            if modal not in (2, 3):
                bad(n, "I/J outside G2/G3")
            elif len({w for w, _ in centers}) != len(centers):
                bad(n, "duplicate arc centre word")
            elif not any(v for _, v in centers):
                bad(n, "arc needs a nonzero centre offset")
        if 53 in gs and (gs.count(0) != 1 or axes != {"Z"}):
            bad(n, "G53 only as G53 G0 Z (retract before a tool change)")
        if 4 in gs and (axes or centers or motion):
            bad(n, "G4 dwell on its own line")
        if 4 in gs and "P" not in letters:
            bad(n, "G4 needs P")
        moving = bool(axes or centers) and modal is not None
        if axes and modal is None and 53 not in gs:
            bad(n, "axis words before any G0/G1/G2/G3 or motion cancelled by G80")
        if (motion or axes) and 53 not in gs:
            if not moved:
                missing = [r for r in SETUP_REQUIRED if r not in seen_setup]
                if missing:
                    bad(n, "before the first move the program must set "
                           + ", ".join(m.replace("|", " or ") for m in missing))
            moved = True
        if (moving or motion) and modal in (1, 2, 3) and feed <= 0:
            bad(n, "feed move without a positive F")
        if (moving or motion) and modal in (2, 3):
            if plane != "G17":
                bad(n, "arcs only in G17")
            if "I" not in letters and "J" not in letters:
                bad(n, "arc needs I/J (radius format is excluded)")
            if not (known[0] and known[1]):
                bad(n, "arc start is not known")
        for a in axes:
            known["XYZ".index(a)] = True
    if not any_code and not problems:
        return SubsetResult(False, None, "blank or comment-only program")
    if not problems:
        return SubsetResult(True)
    problems.sort(key=lambda p: p[0] or 0)
    line, reason = problems[0]
    return SubsetResult(False, line, reason, problems)
