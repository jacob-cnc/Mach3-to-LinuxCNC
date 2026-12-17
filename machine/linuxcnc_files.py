"""LinuxCNC tool table and parameter (var) file formats, without LinuxCNC.

Used by LiveBackend in SIM/LIVE. Pure functions so they can be tested
offline. Formats follow LinuxCNC 2.9 (docs: "Tool Table Format" and
"Parameters": G54 X is #5221, each further system +20, G92 is #5211-#5213).
"""

from __future__ import annotations

import configparser
import math
import os
import tempfile
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from machine.interface import WCS_NAMES, ToolEntry

G92_PARAMS = (5211, 5212, 5213)
ACTIVE_WCS_PARAM = 5220


def wcs_params(index: int) -> tuple[int, int, int]:
    """Parameter numbers of X, Y, Z for system ``index`` (0 = G54)."""
    base = 5221 + 20 * index
    return base, base + 1, base + 2


@dataclass(frozen=True)
class ToolLine:
    number: int
    pocket: int
    z_in: float
    diameter_in: float
    comment: str
    extra: tuple = ()      # other words (X, Y, ... offsets), kept verbatim


def parse_tool_table(text: str) -> dict[int, ToolLine]:
    """Tool lines by number. Blank and comment-only lines are dropped."""
    out: dict[int, ToolLine] = {}
    for raw in text.splitlines():
        body, _, comment = raw.partition(";")
        words = body.split()
        if not words:
            continue
        fields: dict[str, str] = {}
        extra = []
        for w in words:
            k, v = w[0].upper(), w[1:]
            if k in "TPZD":
                fields[k] = v
            else:
                extra.append(w)
        try:
            n = int(fields["T"])
        except (KeyError, ValueError):
            continue
        try:
            out[n] = ToolLine(n, int(fields.get("P", n)), float(fields.get("Z", 0.0)),
                              float(fields.get("D", 0.0)), comment.strip(), tuple(extra))
        except ValueError:
            continue
    return out


def _dimension(value: float, signed: bool = False) -> str:
    """Keep the usual six places when lossless, otherwise use plain decimal."""
    short = format(value, "+.6f" if signed else ".6f")
    if float(short) == value:
        return short
    return format(Decimal(str(value)), "+f" if signed else "f")


def format_tool_table(entries: list[ToolEntry], previous: dict[int, ToolLine]) -> str:
    """Tool table text. Pockets and extra words survive from ``previous``."""
    lines = []
    for e in sorted(entries, key=lambda t: t.number):
        prev = previous.get(e.number)
        pocket = prev.pocket if prev else e.number
        extra = (" " + " ".join(prev.extra)) if prev and prev.extra else ""
        comment = f" ;{e.comment}" if e.comment else ""
        lines.append(f"T{e.number} P{pocket}{extra} D{_dimension(e.diameter_in)} "
                     f"Z{_dimension(e.z_offset_in, signed=True)}{comment}")
    return "\n".join(lines) + "\n"


def edit_tool_record(text: str, number: int, entry: Optional[ToolEntry]) -> str:
    """Update one tool, keeping unrelated lines, order and standalone notes."""
    if entry is not None and entry.number != number:
        raise ValueError("tool table entry number mismatch")
    output = []
    seen = set()
    for line in text.splitlines(keepends=True):
        words = line.partition(";")[0].split()
        if not words:
            output.append(line)
            continue
        letters = [word[0].upper() for word in words]
        if len(set(letters)) != len(letters):
            raise ValueError("tool table has duplicate fields in one record")
        record = parse_tool_table(line)
        if not record or seen.intersection(record):
            raise ValueError("tool table has duplicate or unreadable records")
        seen.update(record)
        if number not in record:
            output.append(line)
        elif entry is not None:
            output.append(format_tool_table([entry], record))
    if entry is not None and number not in seen:
        if output and not output[-1].endswith("\n"):
            output.append("\n")
        output.append(format_tool_table([entry], {}))
    return "".join(output)


def write_atomically(path: str, text: str) -> None:
    """Replace ``path`` in one step, keeping its permission bits."""
    folder = os.path.dirname(os.path.abspath(path))
    try:
        mode = os.stat(path).st_mode & 0o7777
    except OSError:
        mode = 0o644
    fd, tmp = tempfile.mkstemp(prefix=".tool-", dir=folder)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def parse_var_file(text: str, *, strict: bool = False) -> dict[int, float]:
    """Keep unambiguous readings for display. Require clean input for replay."""
    params: dict[int, float] = {}
    seen = set()
    for line, raw in enumerate(text.splitlines(), 1):
        parts = raw.split()
        if not parts:
            continue
        try:
            key = int(parts[0])
        except ValueError:
            if strict:
                raise ValueError(f"invalid parameter number at line {line}") from None
            continue
        duplicate = key in seen
        seen.add(key)
        try:
            if duplicate or len(parts) != 2:
                raise ValueError
            value = float(parts[1])
            if not math.isfinite(value):
                raise ValueError
        except ValueError:
            params.pop(key, None)
            if strict:
                problem = "duplicate" if duplicate else "invalid"
                raise ValueError(f"{problem} parameter {key} at line {line}") from None
            continue
        params[key] = value
    return params


def wcs_from_params(params: dict[int, float]) -> tuple:
    return tuple(tuple(params.get(p, 0.0) for p in wcs_params(i)) for i in range(len(WCS_NAMES)))


@dataclass(frozen=True)
class IniFiles:
    profile: Optional[str] = None
    tool_table: str = ""
    parameter_file: str = ""
    linear_units: str = ""
    ini_path: str = ""
    limits: tuple = ()          # ((min, max) for X, Y, Z) in LINEAR_UNITS, if all given
    panel_absent: bool = False
    cam_command: str = ""       # [DISPLAY] CONVERSATIONAL_CAM: command line that starts CAM


def read_ini(ini_path: str) -> IniFiles:
    """The few INI settings the GUI needs; paths made absolute."""
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cp.read(ini_path)
    except configparser.Error:
        return IniFiles()
    folder = os.path.dirname(os.path.abspath(ini_path)) if ini_path else ""

    def path(section: str, key: str) -> str:
        v = cp.get(section, key, fallback="").strip()
        return os.path.join(folder, v) if v else ""

    limits = []
    for axis in "XYZ":
        try:
            limits.append((cp.getfloat(f"AXIS_{axis}", "MIN_LIMIT"),
                           cp.getfloat(f"AXIS_{axis}", "MAX_LIMIT")))
        except (configparser.Error, ValueError):
            limits = []
            break
    return IniFiles(
        ini_path=os.path.abspath(ini_path) if ini_path else "",
        limits=tuple(limits),
        profile=cp.get("MILL_GUI", "PROFILE", fallback=None),
        panel_absent=cp.get("MILL_GUI", "PANEL", fallback="").strip().lower() == "absent",
        tool_table=path("EMCIO", "TOOL_TABLE"),
        parameter_file=path("RS274NGC", "PARAMETER_FILE"),
        linear_units=cp.get("TRAJ", "LINEAR_UNITS", fallback="").strip().lower(),
        cam_command=cp.get("DISPLAY", "CONVERSATIONAL_CAM", fallback="").strip(),
    )
