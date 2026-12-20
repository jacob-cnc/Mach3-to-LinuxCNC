"""Which tool lengths and work offsets the operator actually set up.

LinuxCNC cannot tell "G55 Z is 0.0000 because I touched off" from "never
set". The ledger can: it listens to the backend's command log and, after
each accepted setup command, records the value the controller then reports.
Readiness (machine/readiness.py) compares those records with live values.

Setup commands (the GUI's only writers of these values):

* ``touch_off``       one axis of the active work system (Manual tab)
* ``set_work_offset`` axes of a named system (Offsets tab, probing results)
* ``set_tool``        one tool table entry (Tools tab, setter results)

A record is ``{value, method, time}``. Zero is a valid value; only a missing
record means "not recorded". The ledger never writes LinuxCNC and never
moves anything. It persists as JSON so a restart keeps the records; a value
that changed while the GUI was closed then shows as changed.

Capture is deferred: the command's result arrives before the controller's
status shows the new value. A pending capture completes at the first fresh
snapshot whose value differs from the value at command time, or once
``SETTLE_S`` has passed (the operator may set the value it already had).
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Callable, Optional

from machine.interface import (AXIS_LETTERS, WCS_NAMES, CommandResult, Freshness,
                               MachineSnapshot)

logger = logging.getLogger(__name__)

SETTLE_S = 1.5
MATCH_IN = 1e-6          # recorded and live values agree within this
FORMAT = 1

_METHOD = {"touch_off": "touch-off", "set_work_offset": "offset entry",
           "set_tool": "tool entry"}
_AXIS = re.compile(r"([XYZ])(?=\s*[=+\-\d.])")
_P = re.compile(r"\bP(\d)\b")
_T = re.compile(r"\bT(\d+)\b")


@dataclass(frozen=True)
class Record:
    value: float
    method: str
    time: float

    def when(self) -> str:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(self.time))


def wcs_key(name: str, axis: int) -> str:
    return f"{name}.{AXIS_LETTERS[axis]}"


def tool_key(number: int) -> str:
    return f"T{number}"


def live_value(s: MachineSnapshot, key: str) -> Optional[float]:
    """The controller's current value for a ledger key, or None if unknown."""
    if key.startswith("T"):
        n = int(key[1:])
        hits = [t for t in s.tools if t.number == n]
        return hits[0].z_offset_in if len(hits) == 1 else None
    name, axis = key.rsplit(".", 1)
    if name not in WCS_NAMES:
        return None
    i = WCS_NAMES.index(name)
    o = s.offsets
    if i >= len(o.wcs) or (i < len(o.wcs_available) and not o.wcs_available[i]):
        return None
    v = o.wcs[i][AXIS_LETTERS.index(axis)]
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


def keys_for(command: str, args: str, s: Optional[MachineSnapshot]) -> list:
    """The ledger keys an accepted setup command writes ([] if none or unknown)."""
    if command == "set_tool":
        m = _T.search(args)
        return [tool_key(int(m.group(1)))] if m else []
    if command == "touch_off":
        m = _AXIS.search(args)
        if not m or s is None:
            return []
        return [wcs_key(s.active_wcs, AXIS_LETTERS.index(m.group(1)))]
    if command == "set_work_offset":
        first = args.split(" ", 1)[0]
        if first in WCS_NAMES:                      # mock: "G55 X1.0000 ..."
            name, body = first, args[len(first):]
        else:                                       # live: "G10 L2 P2 X..."
            m = _P.search(args)
            if not m or not 1 <= int(m.group(1)) <= len(WCS_NAMES):
                return []
            name, body = WCS_NAMES[int(m.group(1)) - 1], args[m.end():]
        return [wcs_key(name, AXIS_LETTERS.index(a)) for a in dict.fromkeys(_AXIS.findall(body))]
    return []


class SetupLedger:
    """Records setup commands; ``observe`` every snapshot, ``on_command``
    as the backend's log listener."""

    def __init__(self, path: str = "", clock: Callable[[], float] = time.time) -> None:
        self.path = path
        self._clock = clock
        self.records: dict[str, Record] = {}
        self._pending: dict[str, tuple] = {}    # key -> (method, value before, t0)
        self._last: Optional[MachineSnapshot] = None
        self._muted = 0
        self.load_error = ""
        if path:
            self._load()

    # -- inputs ---------------------------------------------------------
    @contextmanager
    def muted(self):
        """Commands sent inside this block are not setup (dry-run lift and
        restore, machine/dry_run.py)."""
        self._muted += 1
        try:
            yield
        finally:
            self._muted -= 1

    def on_command(self, result: CommandResult, args: str) -> None:
        if self._muted or not result.ok or result.command not in _METHOD:
            return
        s = self._last
        for key in keys_for(result.command, args, s):
            before = live_value(s, key) if s is not None else None
            self._pending[key] = (_METHOD[result.command], before, self._clock())

    def observe(self, s: MachineSnapshot) -> None:
        self._last = s
        if not self._pending or s.freshness is not Freshness.FRESH:
            return
        now = self._clock()
        changed = False
        for key, (method, before, t0) in list(self._pending.items()):
            value = live_value(s, key)
            if value is None:
                if now - t0 > 10 * SETTLE_S:
                    del self._pending[key]          # never readable: record nothing
                continue
            moved = before is None or abs(value - before) > MATCH_IN
            if moved or now - t0 >= SETTLE_S:
                self.records[key] = Record(float(value), method, now)
                del self._pending[key]
                changed = True
        if changed:
            self._save()

    # -- queries --------------------------------------------------------
    def pending(self, key: str) -> bool:
        return key in self._pending

    def get(self, key: str) -> Optional[Record]:
        return self.records.get(key)

    # -- persistence ----------------------------------------------------
    def _load(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            self.load_error = f"setup records unreadable ({e}): every item shows not recorded"
            logger.warning(self.load_error)
            return
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            self.load_error = "setup records in an unknown format: every item shows not recorded"
            return
        for key, r in (data.get("records") or {}).items():
            try:
                v = float(r["value"])
                if math.isfinite(v):
                    self.records[str(key)] = Record(v, str(r["method"]), float(r["time"]))
            except (KeyError, TypeError, ValueError):
                continue

    def _save(self) -> None:
        if not self.path:
            return
        data = {"format": FORMAT, "records": {k: {"value": r.value, "method": r.method,
                                                  "time": r.time}
                                              for k, r in sorted(self.records.items())}}
        folder = os.path.dirname(os.path.abspath(self.path))
        try:
            os.makedirs(folder, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=folder, prefix=".setup-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
            os.replace(tmp, self.path)
        except OSError as e:
            logger.error("Could not save setup records to %s: %s", self.path, e)
