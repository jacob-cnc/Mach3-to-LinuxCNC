"""Job setup for one loaded program: readiness, confirmations and dry run.

Glue between the program gate (what is loaded), the setup ledger (what the
operator set up), readiness (what the program needs) and the dry-run mode
(docs/dry-run-design.md 4-6). No Qt, so the Start rule is unit-testable.

Start rule added on top of ``ProgramGate`` and ``validate_start``:

* LIVE: a Start needs the dry run applied (read back) and readiness clear.
  Cutting (LIVE without dry run) stays refused: not released.
* SIM: the same rule applies while a dry run is armed, so the flow can be
  rehearsed; otherwise SIM keeps its existing gate only.
* Any mode: while dry-run offsets are still lifted after an end, E-stop or
  crash, nothing new may start or be checked until they are restored.

Confirmations belong to one load (``gate.loaded.load``) and hold the value
they saw: reloading, or the value changing, voids them.
"""

from __future__ import annotations

import os
from typing import Optional

from machine.dry_run import DryRun
from machine.interface import MachineBackend, MachineSnapshot, OperatingMode
from machine.readiness import CONFIRMABLE, Readiness, Requirements, evaluate, requirements
from machine.setup_ledger import SetupLedger

LEDGER_FILE = "mill-setup-records.json"
DRY_RUN_FILE = "mill-dry-run-restore.json"


def records_folder(backend: MachineBackend) -> str:
    """Beside the LinuxCNC parameter file (same lifetime as the offsets it
    describes). Offline mock has no persistent machine: no folder."""
    if backend.mode is OperatingMode.OFFLINE:
        return ""
    files = backend.controller_files()
    path = getattr(files, "parameter_file", "") if files is not None else ""
    return os.path.dirname(os.path.abspath(path)) if path else ""


class JobSetup:
    def __init__(self, backend: MachineBackend, gate, folder: Optional[str] = None) -> None:
        self.backend = backend
        self.gate = gate
        folder = records_folder(backend) if folder is None else folder
        self.ledger = SetupLedger(os.path.join(folder, LEDGER_FILE) if folder else "")
        self.dry_run = DryRun(backend, os.path.join(folder, DRY_RUN_FILE) if folder else "",
                              self.ledger)
        backend.add_log_listener(self._on_command)
        self.confirmed: dict[str, float] = {}
        self._load_key = None
        self._req: Requirements = Requirements()
        self.readiness: Readiness = Readiness()
        self._snap: Optional[MachineSnapshot] = None

    def _on_command(self, result, args) -> None:
        # While offsets are lifted, a setup write would record a lifted value
        # (and the restore overwrites work offsets anyway): not setup.
        if not self.dry_run.armed:
            self.ledger.on_command(result, args)

    # -- per tick -------------------------------------------------------
    def observe(self, s: MachineSnapshot) -> None:
        self._snap = s
        self.ledger.observe(s)
        self.dry_run.observe(s)
        loaded = self.gate.loaded
        key = (loaded.load, loaded.digest) if loaded is not None else None
        if key != self._load_key:
            self._load_key = key
            self.confirmed = {}
            self._req = requirements(loaded.text) if loaded is not None else Requirements()
        self.readiness = evaluate(self._req, s, self.ledger, self.confirmed,
                                  self.dry_run.shift())

    @property
    def requirements(self) -> Requirements:
        return self._req

    # -- operator actions -----------------------------------------------
    def confirm(self, key: str) -> str:
        """Confirm one unrecorded or changed item at its current value."""
        row = next((r for r in self.readiness.rows if r.key == key), None)
        if row is None:
            return "not required by the loaded program"
        if row.state not in CONFIRMABLE or row.value is None:
            return f"{row.label} {row.detail}"
        self.confirmed[key] = row.value
        if self._snap is not None:
            self.observe(self._snap)
        return ""

    def arm_dry_run(self, lift_in: float) -> str:
        if self.gate.loaded is None:
            return "load a program first"
        return self.dry_run.arm(self._snap, list(self._req.wcs), lift_in)

    def end_dry_run(self) -> str:
        return self.dry_run.end()

    # -- rules ----------------------------------------------------------
    def check_block_reason(self) -> str:
        return self.dry_run.check_block_reason()

    def start_block_reason(self, s: MachineSnapshot) -> str:
        why = self.dry_run.block_reason()
        if why:
            return why
        live = self.backend.mode is OperatingMode.LIVE
        if not live and not self.dry_run.armed:
            return ""
        if not self.dry_run.armed:
            return "LIVE cutting is not released: arm Dry run on the Run tab"
        if not self.dry_run.applied(s):
            return "dry run not applied yet (spindle inhibit or lifted offsets not read back)"
        if self.gate.loaded is None or set(self._req.wcs) != set(self.dry_run.originals):
            return "dry run was armed for another program: end it and arm again"
        return self.readiness.block_reason()

    def status(self, s: Optional[MachineSnapshot]) -> tuple[str, str]:
        """One line for the Run tab: (text, chip kind)."""
        band = self.dry_run.band(s)
        if self.dry_run.message:
            return self.dry_run.message, "error"
        if band:
            return band, "warn" if self.dry_run.restoring else "info"
        if self.gate.loaded is None:
            return "", "idle"
        why = self.readiness.block_reason()
        return (why, "warn") if why else ("Setup: every required tool and offset is set", "ok")
