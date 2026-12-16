"""Check a program with LinuxCNC's own interpreter before it is run (P4.7).

The editor preview (machine/gcode_sim.py) is a rough guide. This module runs
the real RS274NGC interpreter in its standalone form (``rs274``) against the
controller's INI, tool table and parameter file, and reports:

* the first interpreter error and its source line, and
* the machine-coordinate extents of every move, compared with the INI soft
  limits, so a program that would run off the travel is caught before Start.
  An axis counts from the first line that writes it (rs274 starts from an
  assumed machine zero). Incremental (G91) moves are taken as written.

Nothing on the controller is touched: the tool table and parameter file are
copied to a temporary folder first, because the standalone interpreter may
write its parameter file on exit. ``rs274`` exists only where LinuxCNC is
installed (the machine PC and the SIM container), so the offline Windows
build reports the check as unavailable rather than guessing.

How the canonical output is read: positions are in program coordinates (the
interpreter applies no offsets); SET_G5X_OFFSET, SET_G92_OFFSET and
USE_TOOL_LENGTH_OFFSET report the offsets separately, each in the length
units active when it is emitted. Machine = program + G5x + G92 + tool offset.
Every line of the copy carries N<source line>, so canonical calls and the
error text name the source line exactly.
"""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from machine.linuxcnc_files import IniFiles, _dimension, parse_var_file, wcs_params
from machine.units import MM_PER_INCH

TIMEOUT_S = 20.0
_CANON = re.compile(r"^\s*\d+\s+N(\d+|\.+)\s+([A-Z0-9_]+)\((.*)\)\s*$")
_LEADING_N = re.compile(r"^\s*[Nn]\s*\d+\s*")
_NUM = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
MOVES = ("STRAIGHT_TRAVERSE", "STRAIGHT_FEED", "ARC_FEED", "STRAIGHT_PROBE")


@dataclass
class Extents:
    lo: list = field(default_factory=lambda: [math.inf] * 3)
    hi: list = field(default_factory=lambda: [-math.inf] * 3)
    lines: list = field(default_factory=lambda: [[0, 0], [0, 0], [0, 0]])  # line at lo/hi

    def add(self, p, line: int, known=(True, True, True)) -> None:
        for i in range(3):
            if not known[i]:
                continue
            if p[i] < self.lo[i]:
                self.lo[i], self.lines[i][0] = p[i], line
            if p[i] > self.hi[i]:
                self.hi[i], self.lines[i][1] = p[i], line

    @property
    def empty(self) -> bool:
        return all(v == math.inf for v in self.lo)


@dataclass
class ProgramCheck:
    available: bool
    ok: bool = False
    error: str = ""
    error_line: Optional[int] = None
    extents: Extents = field(default_factory=Extents)    # machine coordinates, inches
    limit_problems: list = field(default_factory=list)  # (axis, line, text)
    tools: list = field(default_factory=list)
    moves: int = 0
    notes: list = field(default_factory=list)
    complete: bool = True        # False when part of the path was not analysed

    start_machine: Optional[tuple] = None
    first_moves: list = field(default_factory=list)  # line, canon motion, machine XYZ inches

    @property
    def passed(self) -> bool:
        return self.available and self.ok and self.complete and not self.limit_problems

    def summary(self) -> str:
        if not self.available:
            return self.error
        if not self.ok:
            where = f"line {self.error_line}: " if self.error_line else ""
            return f"Interpreter error, {where}{self.error}"
        if self.limit_problems:
            axis, line, text = self.limit_problems[0]
            more = len(self.limit_problems) - 1
            return f"Beyond travel: {text} (line {line})" + (f", and {more} more" if more else "")
        if not self.complete:
            return "Incomplete: " + "; ".join(self.notes)
        return f"Interpreter OK: {self.moves} moves, all inside the soft limits"


def find_rs274() -> Optional[str]:
    """The standalone interpreter, if LinuxCNC is installed here."""
    found = shutil.which("rs274")
    if found:
        return found
    home = os.environ.get("EMC2_HOME") or os.environ.get("LINUXCNC_HOME")
    if home:
        cand = os.path.join(home, "bin", "rs274")
        if os.access(cand, os.X_OK):
            return cand
    return None


def number_lines(text: str, preamble: tuple = ()) -> str:
    """Copy of the program with N<line> on every line (N0 for the preamble)."""
    out = [f"N0 {p}" for p in preamble]
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r")
        stripped = line.strip()
        if not stripped or stripped.startswith("%"):
            out.append(line)
            continue
        out.append(f"N{n} " + _LEADING_N.sub("", line))
    return "\n".join(out) + "\n"


def _nums(args: str) -> list:
    return [float(v) for v in _NUM.findall(args)]


def axis_words(text: str) -> dict:
    """Source line -> axis letters written on it (comments removed)."""
    out = {}
    for n, raw in enumerate(text.splitlines(), 1):
        code = re.sub(r"\([^)]*\)", " ", raw).split(";", 1)[0].upper()
        found = {a for a in "XYZ" if re.search(a + r"\s*[-+.\d\[#]", code)}
        if found:
            out[n] = found
    return out


_MIN_FIELDS = {**dict.fromkeys(MOVES, 3), "ARC_FEED": 6, "SET_G5X_OFFSET": 4,
               "SET_G92_OFFSET": 3, "USE_TOOL_LENGTH_OFFSET": 3, "SET_XY_ROTATION": 1}


def _invalid_geometry(call, args, values):
    if call == "USE_LENGTH_UNITS":
        return args.strip() not in ("MM", "INCHES", "CANON_UNITS_MM", "CANON_UNITS_INCHES")
    if call not in _MIN_FIELDS:
        return False
    if (len(values) < _MIN_FIELDS[call] or not all(map(math.isfinite, values))
            or any(not part.strip() for part in args.split(","))
            or any(not _NUM.fullmatch(field) for field in args.replace(",", " ").split())):
        return True
    return call == "ARC_FEED" and (not values[4].is_integer() or values[4] == 0)


def parse_canon(output: str, limits: tuple = (), commanded: Optional[dict] = None) -> ProgramCheck:
    """Read rs274 output (see module docstring).

    ``commanded`` maps source lines to the axis letters written on them. rs274
    starts from an assumed position (machine zero), so an axis counts toward
    the extents only from the first line that commands it. Without the map
    every axis counts (unit tests).
    """
    res = ProgramCheck(available=True, ok=True)
    scale = 1.0 / MM_PER_INCH            # rs274 starts in mm canon units
    g5x = [0.0, 0.0, 0.0]
    g92 = [0.0, 0.0, 0.0]
    tlo = [0.0, 0.0, 0.0]
    pos = None
    known = [commanded is None] * 3
    plane = "XY"
    last_line = 0
    lines = output.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        i += 1
        if raw.strip() in ("", "executing"):
            continue
        m = _CANON.match(raw)
        if not m:
            # Error: the message, then the offending source text with its N word.
            res.ok = False
            res.error = raw.strip()
            nxt = lines[i].strip() if i < len(lines) else ""
            mm = re.match(r"[Nn](\d+)\b", nxt)
            res.error_line = int(mm.group(1)) if mm else (last_line or None)
            if res.error_line == 0:
                res.error_line = None
            break
        n, call, args = m.groups()
        if n.isdigit():
            last_line = int(n)
        v = _nums(args)
        if _invalid_geometry(call, args, v):
            res.complete = False
            res.notes.append(f"line {last_line}: malformed {call} data")
            break
        if call == "USE_LENGTH_UNITS":
            scale = 1.0 if "INCHES" in args else 1.0 / MM_PER_INCH
        elif call == "SET_G5X_OFFSET" and len(v) >= 4:
            g5x = [x * scale for x in v[1:4]]
        elif call == "SET_G92_OFFSET" and len(v) >= 3:
            g92 = [x * scale for x in v[0:3]]
        elif call == "USE_TOOL_LENGTH_OFFSET" and len(v) >= 3:
            tlo = [x * scale for x in v[0:3]]
        elif call == "SELECT_PLANE":
            plane = "XZ" if "XZ" in args else "YZ" if "YZ" in args else "XY"
        elif call == "SET_XY_ROTATION" and v and abs(v[0]) > 1e-9:
            res.notes.append(f"line {last_line}: XY rotation {v[0]:g} deg is not checked")
            res.complete = False
        elif call == "CHANGE_TOOL" and v:
            res.tools.append(int(v[0]))
        elif call in MOVES and len(v) >= 3:
            xy_known = known[0] and known[1]
            if commanded is not None:
                for a in commanded.get(last_line, ()):
                    known["XYZ".index(a)] = True
            off = [g5x[k] + g92[k] + tlo[k] for k in range(3)]
            if call == "ARC_FEED" and plane != "XY":
                # first/second/axis = Z/X/Y (G18) or Y/Z/X (G19), LinuxCNC canon.
                f, sec, ax = (x * scale for x in (v[0], v[1], v[5]))
                end = [sec, ax, f] if plane == "XZ" else [ax, f, sec]
                pts = [end]
                note = f"{plane} arcs are checked at their end points only"
                res.complete = False
                if note not in res.notes:
                    res.notes.append(note)
            elif call == "ARC_FEED":
                if pos is None or not xy_known:
                    res.complete = False
                    res.notes.append(f"line {last_line}: arc has no known start")
                end, pts = _arc_points(v, scale, pos)
            else:
                end = [x * scale for x in v[0:3]]
                pts = [end]
            for p in pts:
                res.extents.add([p[k] + off[k] for k in range(3)], last_line, known)
            if last_line > 0 and commanded is None and len(res.first_moves) < 2:
                res.first_moves.append((last_line, call, tuple(end[k] + off[k] for k in range(3))))
            pos = end
            res.moves += 1
    if res.extents.empty:
        res.complete = False
        res.notes.append("no measured XYZ extents in interpreter output")
    if len(limits) != 3 or any(len(pair) != 2 or not all(map(math.isfinite, pair))
                               or pair[0] >= pair[1] for pair in limits):
        res.complete = False
        res.notes.append("missing or invalid XYZ travel limits")
    elif not res.extents.empty:
        for k, axis in enumerate("XYZ"):
            lo, hi = limits[k]
            if res.extents.lo[k] < lo - 1e-6:
                res.limit_problems.append(
                    (axis, res.extents.lines[k][0],
                     f"{axis} reaches {res.extents.lo[k]:.4f} in, below {lo:.4f}"))
            if res.extents.hi[k] > hi + 1e-6:
                res.limit_problems.append(
                    (axis, res.extents.lines[k][1],
                     f"{axis} reaches {res.extents.hi[k]:.4f} in, above {hi:.4f}"))
    return res


def _arc_points(v: list, scale: float, start) -> tuple:
    """ARC_FEED(first_end, second_end, first_axis, second_axis, rotation,
    axis_end_point, ...) in the XY plane (G17). Returns the end point and the
    end plus every quadrant extreme the arc passes, so the box is exact."""
    x1, y1, cx, cy = (val * scale for val in v[0:4])
    rot = int(v[4])
    z1 = v[5] * scale
    end = [x1, y1, z1]
    if start is None:
        return end, [end]
    x0, y0 = start[0], start[1]
    r = math.hypot(x0 - cx, y0 - cy)
    a0 = math.atan2(y0 - cy, x0 - cx)
    a1 = math.atan2(y1 - cy, x1 - cx)
    ccw = rot > 0
    sweep = (a1 - a0) % (2 * math.pi) if ccw else -((a0 - a1) % (2 * math.pi))
    if abs(sweep) < 1e-12:
        sweep = 2 * math.pi if ccw else -2 * math.pi          # full circle
    turns = abs(rot) - 1
    if turns > 0:
        sweep += math.copysign(2 * math.pi * turns, sweep)
    pts = [end]
    for q in range(-8, 9):                                     # quadrant angles
        ang = q * math.pi / 2
        t = (ang - a0) / sweep if sweep else -1
        if 0 < t < 1:
            pts.append([cx + r * math.cos(ang), cy + r * math.sin(ang),
                        start[2] + (z1 - start[2]) * t])
    return end, pts


def live_params(offsets) -> dict:
    """Parameter-file values for the controller's LIVE offsets (an
    interface.OffsetTable). LinuxCNC writes its parameter file only when the
    interpreter re-synchronises, so a just-touched work zero can be missing
    from it; the check patches its copy with these. Inches."""
    if offsets is None:
        return {}
    i = offsets.active_index
    out = {5220: float(i + 1)}
    if offsets.wcs_live[i]:
        out.update(zip(wcs_params(i), offsets.wcs[i]))
    out.update(zip((5211, 5212, 5213), offsets.g92))
    out[5210] = 1.0 if any(abs(v) > 1e-12 for v in offsets.g92) else 0.0
    return out


def _parameter_bytes(src: str) -> Optional[bytes]:
    try:
        return Path(src).read_bytes() if src else None
    except FileNotFoundError:
        # A new SIM session can start before the first parameter save.
        return None


def _write_var(src: str, dst: str, overrides: dict) -> Optional[bytes]:
    original = _parameter_bytes(src)
    params = parse_var_file((original or b"").decode("utf-8"), strict=True)
    if any(not math.isfinite(v) for v in overrides.values()):
        raise ValueError("nonfinite parameter override")
    params.update(overrides)
    with open(dst, "w") as f:
        f.writelines(f"{k}\t{_dimension(v)}\n" for k, v in sorted(params.items()))
    return original


def checker_env(private_dir: str) -> dict:
    """Environment for the standalone interpreter.

    LinuxCNC 2.9 shares tool data through ``$HOME/.tool.mmap``. Standalone
    rs274 is a *creator* of that file: it opens it with O_TRUNC and unlinks it
    on exit. Run with the controller's HOME, it truncates the running
    controller's mapping and milltask dies with SIGBUS on its next tool read
    (found in SIM, core dump in tooldata_mmap.cc tool_mmap_mutex_get). HOME
    therefore points at the check's private directory."""
    return dict(os.environ, HOME=private_dir)


def check_program(text: str, ini: IniFiles, tool: int = 0, tlo_active: bool = False,
                  rs274: Optional[str] = None, params: Optional[dict] = None,
                  pose_in: Optional[tuple] = None) -> ProgramCheck:
    """Run the controller's interpreter on ``text``. Never touches the
    controller's own files. ``params`` overrides parameter-file values in the
    temporary copy (see live_params). ``pose_in`` is the machine position the
    program will start from: the check copy first moves there with G53 (before
    any tool length applies), so every axis is known from the first line."""
    exe = rs274 or find_rs274()
    if not exe:
        return ProgramCheck(False, error="Interpreter check needs LinuxCNC (SIM or LIVE)")
    if not ini.ini_path:
        return ProgramCheck(False, error="Interpreter check: controller INI not known")
    if ini.linear_units not in ("inch", "in"):
        return ProgramCheck(False, error="Interpreter check: machine units are not inch")
    preamble = (f"T{tool} M6", f"G43 H{tool}") if tool > 0 and tlo_active else \
        ((f"T{tool} M6",) if tool > 0 else ())
    if pose_in is not None:
        preamble = ("G20 G53 G0 " + " ".join(f"{a}{_dimension(v)}" for a, v in zip("XYZ", pose_in)),) \
            + preamble
    with tempfile.TemporaryDirectory(prefix="mill-check-") as tmp:
        tbl = os.path.join(tmp, "tool.tbl")
        var = os.path.join(tmp, "check.var")
        try:
            tools = Path(ini.tool_table).read_bytes() if ini.tool_table else b""
            Path(tbl).write_bytes(tools)
        except OSError as exc:
            return ProgramCheck(False, error=f"Interpreter tool table copy failed: {exc}")
        try:
            original = _write_var(ini.parameter_file, var, params or {})
        except (OSError, ValueError) as exc:
            return ProgramCheck(False, error=f"Interpreter parameter check failed: {exc}")
        prog = os.path.join(tmp, "program.ngc")
        with open(prog, "w", encoding="utf-8") as f:
            f.write(number_lines(text, preamble))
        try:
            out = subprocess.run([exe, "-i", ini.ini_path, "-t", tbl, "-v", var, "-g", prog],
                                 cwd=tmp, capture_output=True, text=True,
                                 timeout=TIMEOUT_S, stdin=subprocess.DEVNULL,
                                 env=checker_env(tmp))
        except subprocess.TimeoutExpired:
            return ProgramCheck(True, ok=False,
                                error=f"interpreter did not finish in {TIMEOUT_S:g} s "
                                      "(endless loop?)")
        except OSError as e:
            return ProgramCheck(False, error=f"Interpreter check could not start: {e}")
        try:
            if ini.tool_table and Path(ini.tool_table).read_bytes() != tools:
                return ProgramCheck(False, error="Tool table changed during check. Check again.")
            if _parameter_bytes(ini.parameter_file) != original:
                return ProgramCheck(False, error="Parameter file changed during check. Check again.")
        except OSError as exc:
            return ProgramCheck(False, error=f"Cannot verify interpreter source files: {exc}")
    res = parse_canon(out.stdout + out.stderr, ini.limits,
                      None if pose_in is not None else axis_words(text))
    if pose_in is not None:
        res.start_machine = tuple(pose_in)
    if res.ok and out.returncode != 0 and not res.error:
        res.ok = False
        res.error = f"interpreter exit status {out.returncode}"
    return res
