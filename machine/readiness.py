"""Setup readiness of a program on this mill (docs/dry-run-design.md 4-5).

Mirrors the lathe controller's rule (Conversational-Lathe
convlathe/controller/readiness.py): requirements come from **executable
words only**. Comments, the CAM tool list and ``CAM_TOOL_V1`` records never
create a requirement (machine/cam_tools.py compares those, advisory only).

* tools: ``T n`` with ``M6`` (same or later line), ``M61 Q n``, ``G43 H n``
* work systems: every ``G54``..``G59.3`` word; each needs X, Y and Z

Each requirement gets one row. A row blocks a LIVE Start when the tool is
not in the table, the value changed since it was recorded, or it was never
recorded and the operator has not confirmed it for this load. A
confirmation holds the value it saw; any later change voids it. A nonzero
G92 offset blocks too (programs in the subset never set one).

Pure functions on text and snapshots: no Qt, no I/O.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Mapping, Optional

from machine.interface import AXIS_LETTERS, WCS_NAMES, MachineSnapshot
from machine.setup_ledger import MATCH_IN, SetupLedger, live_value, tool_key, wcs_key

_WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
_PAREN = re.compile(r"\([^)]*\)")
_WCS_BY_CODE = {Decimal(n[1:]): n for n in WCS_NAMES}


class State(Enum):
    SET = "set"                     # recorded and unchanged
    CONFIRMED = "confirmed"         # operator confirmed this value for this load
    PENDING = "pending"             # a setup command is being captured
    NOT_RECORDED = "not recorded"
    CHANGED = "changed"             # differs from the recorded value
    MISSING = "missing"             # tool not in the table / value unreadable


BLOCKING = (State.PENDING, State.NOT_RECORDED, State.CHANGED, State.MISSING)
CONFIRMABLE = (State.NOT_RECORDED, State.CHANGED)


@dataclass(frozen=True)
class Requirements:
    tools: dict = field(default_factory=dict)       # number -> first source line
    wcs: dict = field(default_factory=dict)         # name -> first source line


@dataclass(frozen=True)
class Row:
    key: str                        # ledger key, e.g. "T4" or "G55.Z"
    label: str                      # "T4 length" / "G55 Z"
    line: int                       # first program line that needs it
    state: State
    value: Optional[float]          # live value, inches
    detail: str

    @property
    def blocking(self) -> bool:
        return self.state in BLOCKING


@dataclass(frozen=True)
class Readiness:
    rows: tuple = ()
    problems: tuple = ()            # blocking texts not tied to a row (G92)

    @property
    def ok(self) -> bool:
        return not self.problems and not any(r.blocking for r in self.rows)

    def block_reason(self) -> str:
        if self.problems:
            return self.problems[0]
        bad = [r for r in self.rows if r.blocking]
        if not bad:
            return ""
        more = f" (+{len(bad) - 1} more)" if len(bad) > 1 else ""
        return f"setup: {bad[0].label} {bad[0].detail}{more}"


def requirements(text: str) -> Requirements:
    tools: dict = {}
    wcs: dict = {}
    pending_t: Optional[tuple] = None           # (number, line) of the last T word
    for n, raw in enumerate(text.splitlines(), 1):
        code = _PAREN.sub(" ", raw).split(";", 1)[0]
        words = [(w.upper(), Decimal(v)) for w, v in _WORD.findall(code)]
        line_t = None
        has_m6 = False
        for letter, value in words:
            if letter == "T" and value == int(value):
                line_t = int(value)
            elif letter == "M" and value == 6:
                has_m6 = True
            elif letter == "M" and value == 61:
                q = [v for w, v in words if w == "Q"]
                if q and q[0] == int(q[0]):
                    tools.setdefault(int(q[0]), n)
            elif letter == "G" and value == 43:
                h = [v for w, v in words if w == "H"]
                if h and h[0] == int(h[0]) and int(h[0]) > 0:
                    tools.setdefault(int(h[0]), n)
            elif letter == "G" and value in _WCS_BY_CODE:
                wcs.setdefault(_WCS_BY_CODE[value], n)
        if line_t is not None:
            pending_t = (line_t, n)
        if has_m6 and pending_t is not None and pending_t[0] > 0:
            tools.setdefault(pending_t[0], pending_t[1])
    return Requirements(dict(sorted(tools.items())), wcs)


def _row(key: str, label: str, line: int, s: MachineSnapshot, ledger: SetupLedger,
         confirmed: Mapping[str, float], missing_text: str,
         shift: Mapping[str, float]) -> Row:
    value = live_value(s, key)
    if value is not None:
        value -= shift.get(key, 0.0)
    if value is None:
        return Row(key, label, line, State.MISSING, None, missing_text)
    if ledger.pending(key):
        return Row(key, label, line, State.PENDING, value, "is being recorded")
    rec = ledger.get(key)
    if rec is not None and abs(rec.value - value) <= MATCH_IN:
        return Row(key, label, line, State.SET, value, f"set by {rec.method}, {rec.when()}")
    c = confirmed.get(key)
    if c is not None and abs(c - value) <= MATCH_IN:
        return Row(key, label, line, State.CONFIRMED, value, "confirmed for this load")
    if rec is not None:
        return Row(key, label, line, State.CHANGED, value,
                   f"changed outside the GUI (recorded {rec.value:.4f}, now {value:.4f})")
    return Row(key, label, line, State.NOT_RECORDED, value,
               "not recorded: set it, or confirm it")


def evaluate(req: Requirements, s: MachineSnapshot, ledger: SetupLedger,
             confirmed: Optional[Mapping[str, float]] = None,
             shift: Optional[Mapping[str, float]] = None) -> Readiness:
    """``shift`` (ledger key -> inches) is subtracted from live values first:
    the dry-run lift, so a lifted G54 Z is judged at its real value."""
    confirmed = confirmed or {}
    shift = shift or {}
    rows = []
    for number, line in req.tools.items():
        rows.append(_row(tool_key(number), f"T{number} length", line, s, ledger, confirmed,
                         "is not in the tool table", shift))
    for name, line in req.wcs.items():
        for axis in range(3):
            rows.append(_row(wcs_key(name, axis), f"{name} {AXIS_LETTERS[axis]}", line, s,
                             ledger, confirmed, "is unavailable", shift))
    problems = []
    g92 = s.offsets.g92
    if any(not math.isfinite(v) or abs(v) > MATCH_IN for v in g92):
        problems.append("setup: a G92 offset is active: clear G92 first")
    return Readiness(tuple(rows), tuple(problems))
