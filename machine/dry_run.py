"""Air-cut (dry run) mode: lifted work offsets plus the HAL spindle inhibit.

docs/dry-run-design.md section 6. Arming:

1. persist a restore record (the original Z of every work system the
   program uses) next to the setup ledger, BEFORE any write;
2. ask HAL for the spindle inhibit (``backend.set_dry_run(True)``);
3. write original Z + lift to each of those systems (``set_work_offset``),
   with the setup ledger muted so these writes never count as setup.

The dry run counts as *applied* only from read-back: HAL reports the
inhibit, and every system reads its original Z plus the lift.

Ending (operator, program end, abort, E-stop) writes the originals back and
drops the inhibit. The record is deleted only once every original reads
back. A record found at start-up means the offsets may still be lifted: the
GUI must refuse Check, Start and setup edits until ``restore`` succeeds.

No Qt. The GUI calls ``observe`` on every snapshot.
"""

from __future__ import annotations

import json
import logging
import math
import os
import tempfile
import time
from contextlib import nullcontext
from typing import Optional

from machine.cycle import ProgramState
from machine.interface import (DRY_RUN_LIFT_MAX_IN, DRY_RUN_LIFT_MIN_IN, WCS_NAMES,
                               Freshness, MachineBackend, MachineSnapshot, PowerState)

logger = logging.getLogger(__name__)

MATCH_IN = 1e-5
FORMAT = 1
ACTIVE = (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT)


def _z(s: MachineSnapshot, name: str) -> Optional[float]:
    i = WCS_NAMES.index(name)
    o = s.offsets
    if i >= len(o.wcs) or (i < len(o.wcs_available) and not o.wcs_available[i]):
        return None
    v = o.wcs[i][2]
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


class DryRun:
    def __init__(self, backend: MachineBackend, path: str = "", ledger=None) -> None:
        self.backend = backend
        self.path = path
        self.ledger = ledger
        self.lift: float = 0.0
        self.originals: dict[str, float] = {}     # system -> original Z, inches
        self.restoring = False                    # a restore is owed
        self.message = ""
        self.unknown = False                      # record unreadable: lift unknown
        self._last: Optional[MachineSnapshot] = None
        self._was_active = False
        self._was_applied = False
        self._restore_sent = False
        self._applied_at = 0.0
        self._load()

    # -- state ----------------------------------------------------------
    @property
    def armed(self) -> bool:
        """Offsets are (or may be) lifted and not yet restored."""
        return bool(self.originals) or self.unknown

    def applied(self, s: MachineSnapshot) -> bool:
        """Read-back: inhibit on in HAL and every system at original + lift."""
        if not self.armed or self.restoring or not s.dry_run.active \
                or not s.dry_run.spindle_inhibited:
            return False
        for name, z in self.originals.items():
            live = _z(s, name)
            if live is None or abs(live - (z + self.lift)) > MATCH_IN:
                return False
        return not self.unknown

    def shift(self) -> dict:
        """Ledger key -> lift, so readiness judges the un-lifted values."""
        return {f"{name}.Z": self.lift for name in self.originals} if self.armed else {}

    SETTLE_S = 2.0     # LinuxCNC rewrites the parameter file just after G10

    def check_block_reason(self) -> str:
        """A Check taken while the lift is still being written would read
        the old parameter file: the gate then refuses Start ("interpreter
        setup files changed"). Seen in SIM on LinuxCNC 2.9.4."""
        why = self.block_reason()
        if why or not self.armed:
            return why
        if not self._was_applied:
            return "dry run arming: wait for the lifted offsets to read back"
        if time.monotonic() - self._applied_at < self.SETTLE_S:
            return "dry run offsets settling: Check again in a moment"
        return ""

    def block_reason(self) -> str:
        """Why setup edits, Check of another program, or a non-dry Start must wait."""
        if self.unknown:
            return "dry-run record unreadable: check the work offsets by hand"
        if self.restoring:
            return "dry-run offsets are still lifted: restore them first"
        return ""

    def band(self, s: Optional[MachineSnapshot]) -> str:
        if not self.armed:
            return ""
        if self.unknown:
            return "DRY RUN RECORD UNREADABLE: check every work offset by hand"
        if self.restoring:
            return f"DRY RUN OFFSETS STILL LIFTED +{self.lift:.3f} Z: restore before anything else"
        if s is not None and self.applied(s):
            return f"DRY RUN +{self.lift:.3f} Z, SPINDLE OFF"
        return f"DRY RUN arming +{self.lift:.3f} Z: waiting for read-back"

    # -- arming ---------------------------------------------------------
    def arm_block_reason(self, s: Optional[MachineSnapshot], systems, lift: float) -> str:
        if self.armed:
            return "dry run already armed" if not self.restoring else self.block_reason()
        if s is None or s.freshness is not Freshness.FRESH:
            return "no fresh machine data"
        if s.power is not PowerState.ON:
            return "machine is not on"
        if s.program_state in ACTIVE:
            return "program active"
        if not s.all_homed:
            return "machine not homed"
        if not s.at_rest:
            return "axes moving"
        if not s.dry_run.available:
            return "dry run is not wired in this profile"
        if not systems:
            return "the program uses no work system"
        if not (isinstance(lift, (int, float)) and math.isfinite(lift)
                and DRY_RUN_LIFT_MIN_IN <= lift <= DRY_RUN_LIFT_MAX_IN):
            return f"lift must be {DRY_RUN_LIFT_MIN_IN:g} to {DRY_RUN_LIFT_MAX_IN:g} in"
        for name in systems:
            if name not in WCS_NAMES or _z(s, name) is None:
                return f"{name} is unavailable"
        return ""

    def arm(self, s: MachineSnapshot, systems, lift: float) -> str:
        """'' on success (writes sent; ``applied`` confirms), else why not."""
        why = self.arm_block_reason(s, systems, lift)
        if why:
            return why
        originals = {name: _z(s, name) for name in systems}
        self.lift, self.originals = float(lift), originals
        if not self._save():
            self.lift, self.originals = 0.0, {}
            return "cannot save the restore record: dry run not armed"
        r = self.backend.set_dry_run(True)
        if not r.ok:
            self._clear()
            return f"spindle inhibit refused: {r.reason}"
        with self._muted():
            for name, z in originals.items():
                r = self.backend.set_work_offset(name, {2: z + self.lift})
                if not r.ok:
                    self.message = f"lifting {name} refused: {r.reason}"
                    self.restoring = True
                    self.restore()
                    return self.message
        self.message = ""
        return ""

    # -- ending ---------------------------------------------------------
    def end(self) -> str:
        """Operator ends the dry run (or the run finished): restore offsets."""
        if not self.armed:
            return ""
        self.restoring = True
        return self.restore()

    def restore(self) -> str:
        """Write the originals back. '' when the writes were accepted; the
        record goes once ``observe`` reads every original back."""
        if not self.armed:
            return ""
        if self.unknown:
            return self.message
        s = self._last
        if s is not None and s.program_state in ACTIVE:
            return "program active: offsets are restored when it ends"
        self._drop_inhibit(s)
        problems = []
        with self._muted():
            for name, z in self.originals.items():
                if s is not None and (live := _z(s, name)) is not None \
                        and abs(live - z) <= MATCH_IN:
                    continue
                r = self.backend.set_work_offset(name, {2: z})
                if not r.ok:
                    problems.append(f"{name}: {r.reason}")
        self.restoring = True
        self._restore_sent = True
        self.message = ("restore refused, " + "; ".join(problems)) if problems else ""
        return self.message

    def observe(self, s: MachineSnapshot) -> None:
        self._last = s
        active = s.program_state in ACTIVE
        ended = self._was_active and not active
        self._was_active = active
        if not self.armed or self.unknown:
            return
        if not self.restoring and (ended or s.power is not PowerState.ON
                                   or (self._was_applied and not s.dry_run.active)):
            self.restoring = True           # run over, E-stop, or HAL dropped the inhibit
            self._restore_sent = False
        applied = self.applied(s)
        if applied and not self._was_applied:
            self._applied_at = time.monotonic()
        self._was_applied = applied
        if not self.restoring or active or s.freshness is not Freshness.FRESH:
            return
        if all((live := _z(s, n)) is not None and abs(live - z) <= MATCH_IN
               for n, z in self.originals.items()):
            if s.dry_run.active and s.spindle_dir != 0:
                return                      # wait for the spindle command to stop
            self._drop_inhibit(s)
            self._clear()
        elif s.power is PowerState.ON and not self._restore_sent:
            self.restore()                  # once; the operator can retry by hand

    def _drop_inhibit(self, s: Optional[MachineSnapshot]) -> None:
        """Dropping the inhibit while M3 is still commanded would bring back
        the spindle E-stop trip (W1): only once the spindle command is off.
        ``observe`` retries before it clears the record."""
        if s is None or s.spindle_dir == 0 or not s.dry_run.active:
            self.backend.set_dry_run(False)

    def discard_unknown(self) -> None:
        """Operator checked every offset by hand after an unreadable record."""
        if self.unknown:
            self._clear()

    # -- persistence ----------------------------------------------------
    def _muted(self):
        return self.ledger.muted() if self.ledger is not None else nullcontext()

    def _clear(self) -> None:
        self.lift, self.originals, self.restoring, self.message = 0.0, {}, False, ""
        self.unknown = self._was_applied = self._restore_sent = False
        if self.path:
            try:
                os.remove(self.path)
            except FileNotFoundError:
                pass
            except OSError as e:
                logger.error("Could not remove the dry-run restore record: %s", e)

    def _save(self) -> bool:
        if not self.path:
            return True
        data = {"format": FORMAT, "lift": self.lift, "originals": self.originals,
                "time": time.time()}
        folder = os.path.dirname(os.path.abspath(self.path))
        try:
            os.makedirs(folder, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=folder, prefix=".dryrun-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, self.path)
            return True
        except OSError as e:
            logger.error("Could not save the dry-run restore record: %s", e)
            return False

    def _load(self) -> None:
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            originals = {str(k): float(v) for k, v in data["originals"].items()
                         if str(k) in WCS_NAMES and math.isfinite(float(v))}
            lift = float(data["lift"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            # Fail closed: the offsets may be lifted and we cannot say by how much.
            self.message = (f"dry-run restore record unreadable ({e}): check every work "
                            f"offset by hand, then delete {self.path}")
            self.restoring = True
            self.unknown = True
            return
        self.lift, self.originals, self.restoring = lift, originals, True
        self.message = "the last dry run did not finish: restore the work offsets"
