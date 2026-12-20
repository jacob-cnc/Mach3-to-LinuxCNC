"""Program review gate for a fresh Start in SIM (P4.7, docs/program-handoff.md).

The contract, as implemented here:

* Loading goes through ``ProgramGate.load``: the exact bytes are copied to a
  read-only, content-addressed snapshot file and THAT file is what the
  controller loads. The loaded identity is (session, load generation, SHA-256
  digest, setup revision, profile), so a replaced file with the same path,
  size and time is a different identity.
* A check (``begin_check``) captures the identity and every input it uses:
  INI and limits, tool table, spindle tool and G43 state, all work offsets,
  G92, starting pose. It runs the LinuxCNC interpreter on the snapshot bytes
  (machine/program_check.py) AND the subset scan (machine/program_subset.py).
  Beginning a check invalidates any older result; a completion from another
  request, or one whose identity no longer matches, is discarded.
* ``start_block_reason`` is recompared at dispatch. A pass never starts
  motion and never overrides the other start checks. In SIM a fresh Start
  needs a current pass. LIVE starts are refused unless the job setup rules
  (gui/job_setup.py) are attached; they allow a dry run (air cut) only.
  OFFLINE (mock) has no interpreter: the gate is not applied there, and the
  status says so; a mock result can never be promoted to SIM or LIVE.
* Abort, the end of a run, reconnect and reload invalidate the pass. So does
  any idle poll whose identity differs from the pass or the running check:
  returning to the same setup later does not revive it (Codex b21393d).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable, Optional

from machine.cycle import ProgramState
from machine.interface import CommandStatus, Freshness, MachineBackend, MachineSnapshot, OperatingMode
from machine.program_check import ProgramCheck, check_program, live_params
from machine.program_subset import SubsetResult, scan

ACTIVE = (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT)
STAGE_DIR = "industry-mill-loaded"


@dataclass(frozen=True)
class Identity:
    session: int
    load: int
    digest: str
    setup: str
    profile: str


@dataclass(frozen=True)
class Loaded:
    path: str                   # the snapshot file the controller loaded
    digest: str
    name: str                   # what the operator loaded (source file name)
    text: str
    load: int
    restart_preamble_lines: int = 0     # >0: a guided-restart file


@dataclass
class Outcome:
    check: Optional[ProgramCheck]
    subset: Optional[SubsetResult]

    @property
    def passed(self) -> bool:
        return bool(self.check and self.check.passed and self.subset and self.subset.ok)

    def summary(self) -> str:
        if self.check is None:
            return "not checked"
        if not self.check.passed:
            return self.check.summary()
        if self.subset is not None and not self.subset.ok:
            return self.subset.summary()
        return self.check.summary() + "; inside the accepted SIM subset"


def tool_review_problem(s: MachineSnapshot) -> str:
    """The standalone checker reconstructs nonzero compensation with G43 Htool."""
    if s.tool_source_warning:
        return s.tool_source_warning
    length = s.offsets.tool_length_in
    if not math.isfinite(length):
        return "active tool length unavailable"
    if abs(length) <= 1e-12:
        return ""
    matches = [t for t in s.tools if t.number == s.tool]
    if s.tool <= 0 or len(matches) != 1:
        return "active length requires one matching spindle tool in the table"
    z = matches[0].z_offset_in
    if not math.isfinite(z) or abs(z - length) > 1e-9:
        return f"active length differs from T{s.tool} table entry: reconcile and check again"
    return ""


def setup_revision(s: MachineSnapshot, ini) -> str:
    """Digest of everything a check depends on besides the program bytes."""
    o = s.offsets
    data = {
        "ini": [getattr(ini, "ini_path", ""), list(getattr(ini, "limits", ()) or ()),
                getattr(ini, "linear_units", "")],
        "tools": [(t.number, t.z_offset_in, t.diameter_in) for t in s.tools],
        "tool_source_warning": s.tool_source_warning,
        "program_units": s.program_units,
        "spindle_tool": s.tool,
        "tlo": o.tool_length_in,
        "wcs": o.wcs,
        "active": o.active_index,
        "g92": o.g92,
        "rotation": o.rotation_deg,
        "pose": [a.machine_in for a in s.axes],
        "homed": [a.homed for a in s.axes],
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def stage_dir() -> str:
    """A private snapshot folder for this user.

    The temp directory can be shared (``/tmp``), so the folder is per user,
    created 0700, and refused if someone else owns it: nobody else may be
    able to swap a checked snapshot. The files inside are read-only (0444);
    LinuxCNC runs as the same user, so it can still read them."""
    user = "".join(c for c in (os.environ.get("USER") or os.environ.get("USERNAME") or "")
                   if c.isalnum() or c in "-_") or "user"
    folder = os.path.join(tempfile.gettempdir(), f"{STAGE_DIR}-{user}")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    if hasattr(os, "getuid"):
        st = os.stat(folder)
        if st.st_uid != os.getuid():
            raise PermissionError(f"{folder} belongs to another user")
        if st.st_mode & 0o077:
            os.chmod(folder, 0o700)
    return folder


def stage(data: bytes, name: str) -> tuple[str, str]:
    """Write the exact bytes to a read-only, content-addressed snapshot."""
    digest = hashlib.sha256(data).hexdigest()
    folder = stage_dir()
    stem = os.path.splitext(os.path.basename(name))[0] or "program"
    path = os.path.join(folder, f"{stem}-{digest[:12]}.ngc")
    if os.path.exists(path):
        with open(path, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() == digest:
                return path, digest
        os.chmod(path, 0o644)
        os.remove(path)
    tmp = path + ".part"
    if os.path.exists(tmp):                      # left by an interrupted stage
        os.chmod(tmp, 0o644)                     # Windows will not remove read-only
        os.remove(tmp)
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o444)
    os.replace(tmp, path)
    return path, digest


class ProgramGate:
    def __init__(self, backend: MachineBackend,
                 checker: Callable[..., ProgramCheck] = check_program) -> None:
        self.backend = backend
        self.checker = checker
        self.session = 0
        self._connected = False
        self.load_gen = 0
        self.loaded: Optional[Loaded] = None
        self.generation = 0
        self._pending = None            # (generation, Identity, future)
        self.passed: Optional[Identity] = None
        self.outcome: Optional[Outcome] = None
        self._checked_files = None
        self._was_active = False
        self._start_grace_until = 0.0    # see note_started
        self._closed = False
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gate-check")
        self._snap: Optional[MachineSnapshot] = None
        self.on_result: Optional[Callable[[Outcome], None]] = None
        # Job setup rules (gui/job_setup.py): readiness and the dry run.
        # Without them a LIVE Start stays refused.
        self.setup_start_reason: Optional[Callable[[MachineSnapshot], str]] = None
        self.setup_check_reason: Optional[Callable[[], str]] = None

    # ----------------------------------------------------------- identity
    @property
    def profile(self) -> str:
        return self.backend.mode.value

    @property
    def enforced(self) -> bool:
        return self.backend.mode is not OperatingMode.OFFLINE

    def identity(self, s: Optional[MachineSnapshot]) -> Optional[Identity]:
        L = self.loaded
        if s is None or L is None or not s.connected or s.program_file != L.path:
            return None
        return Identity(self.session, L.load, L.digest,
                        setup_revision(s, self.backend.controller_files()), self.profile)

    def close(self) -> None:
        self._closed = True
        self.on_result = None
        self.invalidate()
        self._pool.shutdown(wait=False, cancel_futures=True)

    START_GRACE_S = 3.0

    def note_started(self) -> None:
        """A Start was dispatched from this pass. Motion can begin a poll or
        two before the controller reports the program active; that motion is
        the run itself, not a setup change, so it must not show the operator
        "changed since the Check" for a run that is going normally."""
        self._start_grace_until = time.monotonic() + self.START_GRACE_S

    def invalidate(self) -> None:
        self._start_grace_until = 0.0
        self._checked_files = None
        self.generation += 1
        self._pending = None
        self.passed = None
        self.outcome = None

    # ----------------------------------------------------------- loading
    def load(self, data: bytes, name: str, restart_preamble_lines: int = 0):
        try:
            path, digest = stage(data, name)
        except OSError as e:
            # Logged like any refused command; nothing reaches the controller.
            return self.backend._finish("load_program", name, CommandStatus.REJECTED,
                                        f"cannot stage a snapshot: {e}")
        r = self.backend.load_program(path)
        if r.ok:
            self.load_gen += 1
            self.loaded = Loaded(path, digest, os.path.basename(name),
                                 data.decode("utf-8", errors="replace"), self.load_gen,
                                 restart_preamble_lines)
            self.invalidate()
        return r

    # ----------------------------------------------------------- checking
    def check_block_reason(self, s: Optional[MachineSnapshot]) -> str:
        if self._closed:
            return "display closed"
        if not self.enforced:
            return "Offline mock: no LinuxCNC interpreter to check with"
        if self.backend.controller_files() is None:
            return "not attached to LinuxCNC"
        if self.loaded is None:
            return "load a program first"
        if self.setup_check_reason and (why := self.setup_check_reason()):
            return why
        if s is not None and s.freshness is not Freshness.FRESH:
            return f"machine data {s.freshness.value}: wait for a fresh snapshot"
        if self.identity(s) is None:
            return "the controller has another program loaded"
        if s.program_state in ACTIVE:
            return "program active"
        if problem := tool_review_problem(s):
            return problem
        if not s.at_rest:
            return "axes moving: check when they have stopped"
        return ""

    def _snapshot_problem(self, *, capture=False) -> str:
        """Read the staged file at decision boundaries, never on each display tick."""
        loaded = self.loaded
        if loaded is None:
            return "no loaded snapshot"
        digest = hashlib.sha256()
        try:
            with open(loaded.path, "rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
        except OSError:
            return "snapshot unreadable: reload and check again"
        if digest.hexdigest() != loaded.digest:
            return "snapshot changed: reload and check again"
        # The standalone interpreter also reads these paths. The status
        # snapshot cannot detect an external edit with an unchanged mtime.
        ini = self.backend.controller_files()
        files = []
        for key in ("ini_path", "tool_table", "parameter_file"):
            path = getattr(ini, key, "")
            if not path or not os.path.isfile(path):
                return f"missing interpreter input {key}: check again"
            digest = hashlib.sha256()
            try:
                with open(path, "rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(block)
            except OSError:
                return f"cannot read interpreter input {key}: check again"
            files.append((path, digest.digest()))
        if capture:
            self._checked_files = tuple(files)
        elif self._checked_files != tuple(files):
            return "interpreter setup files changed: reconcile and check again"
        return ""

    def begin_check(self, s: MachineSnapshot) -> str:
        """Start a check of the loaded snapshot; '' or the reason it cannot."""
        why = self.check_block_reason(s)
        if why:
            if s is not None and self.enforced and tool_review_problem(s):
                self.invalidate()
            return why
        self.invalidate()                         # an older result never survives
        why = self._snapshot_problem(capture=True)
        if why:
            self.outcome = Outcome(ProgramCheck(True, ok=False, error=why), None)
            return why
        ident = self.identity(s)
        L = self.loaded
        ini = self.backend.controller_files()
        tools = {t.number for t in s.tools}
        tlo = abs(s.offsets.tool_length_in) > 1e-12
        pose = tuple(a.machine_in for a in s.axes)
        params = live_params(s.offsets)
        checker = self.checker

        def work() -> Outcome:
            chk = checker(L.text, ini, s.tool, tlo, params=params, pose_in=pose)
            sub = scan(L.text, tools, L.restart_preamble_lines, spindle_tool=s.tool)
            return Outcome(chk, sub)

        self._pending = (self.generation, ident, self._pool.submit(work))
        return ""

    @property
    def checking(self) -> bool:
        return self._pending is not None

    def poll(self, s: MachineSnapshot) -> None:
        """Call every GUI tick: session, run-end invalidation, completions."""
        self._snap = s
        if s.connected and not self._connected:
            self.session += 1                     # reconnect = new session
            self.invalidate()
        self._connected = s.connected
        active = s.program_state in ACTIVE
        if self._was_active and not active:
            self.invalidate()                     # run ended or aborted
        self._was_active = active
        # A later return to the same setup cannot revive an old approval.
        # (Not while a program runs: its own motion changes the pose, and the
        # end of the run invalidates the pass anyway.)
        if active:
            self._start_grace_until = 0.0
        elif self.passed is not None and time.monotonic() < self._start_grace_until:
            return                                # dispatched, not yet reported active
        expected = self._pending[1] if self._pending else self.passed
        unusable = s.freshness is not Freshness.FRESH or not s.at_rest
        if expected is not None and (
                (not active and (unusable or self.identity(s) != expected))
                or (active and self._pending is not None)):
            reason = ("setup changed during the check: check again" if self._pending
                      else "setup or program changed since the Check: check again")
            self.invalidate()
            self.outcome = Outcome(ProgramCheck(True, ok=False, error=reason), None)
            if self.on_result:
                self.on_result(self.outcome)
            return
        if self._pending is None:
            return
        gen, ident, fut = self._pending
        if not fut.done():
            return
        self._pending = None
        if gen != self.generation:
            return                                # superseded: discard
        try:
            outcome = fut.result()
        except Exception as e:  # noqa: BLE001 - a failed check is not a pass
            outcome = Outcome(ProgramCheck(True, ok=False, error=f"check failed: {e}"), None)
        if self.identity(s) != ident:
            outcome = Outcome(ProgramCheck(True, ok=False,
                                           error="setup changed during the check: check again"),
                              None)
        if outcome.passed:
            why = self._snapshot_problem()
            if why:
                outcome = Outcome(ProgramCheck(True, ok=False, error=why), None)
        self.outcome = outcome
        if outcome.passed:
            self.passed = ident
        if self.on_result:
            self.on_result(outcome)

    # ----------------------------------------------------------- start
    def start_block_reason(self, s: MachineSnapshot) -> str:
        why = self._start_state_reason(s)
        if (self.enforced and s.program_state not in ACTIVE and tool_review_problem(s)
                and (self.checking or self.passed is not None)):
            self.invalidate()
        if why or not self.enforced:
            return why
        why = self._snapshot_problem()
        if why:
            self.invalidate()
            self.outcome = Outcome(ProgramCheck(True, ok=False, error=why), None)
        return why

    def _start_state_reason(self, s: MachineSnapshot) -> str:
        if not self.enforced:
            return ""
        if self.backend.mode is OperatingMode.LIVE and self.setup_start_reason is None:
            return "LIVE program starts are not released (P4.7)"
        if self.setup_start_reason and (why := self.setup_start_reason(s)):
            return why
        if s.freshness is not Freshness.FRESH:
            return f"machine data {s.freshness.value}"
        if s.program_state not in ACTIVE and (problem := tool_review_problem(s)):
            return problem
        if s.program_state not in ACTIVE and not s.at_rest:
            return "axes moving"
        ident = self.identity(s)
        if ident is None:
            return "the loaded program was not loaded through the GUI: load it again"
        if self._pending is not None:
            return "Check still running"
        if self.passed is None:
            return ("Check failed: " + self.outcome.summary()) if self.outcome \
                else "press Check first: a fresh Start needs a passing check in SIM"
        if self.passed != ident:
            return "setup or program changed since the Check: check again"
        return ""

    def status(self, s: Optional[MachineSnapshot]) -> tuple[str, str]:
        """(text, chip kind) for the Run and Edit tabs."""
        if not self.enforced:
            return "Offline mock: Start is not interpreter-checked", "idle"
        if self.loaded is None:
            return "Nothing loaded through the GUI", "idle"
        tag = f"{self.loaded.name} (snapshot {self.loaded.digest[:8]}, load #{self.loaded.load})"
        if self._pending is not None:
            return f"Checking {tag}...", "info"
        if s is not None and s.program_state in ACTIVE and self.passed is not None:
            # Its own motion changes the pose: not a setup change (walkthrough).
            return f"Running {tag}: checked before Start", "ok"
        why = self._start_state_reason(s) if s is not None else "no data"
        if not why:
            return f"Check passed for {tag}: bytes rechecked at Start", "ok"
        return f"{tag}: {why}", "warn" if self.outcome is None else "error"
