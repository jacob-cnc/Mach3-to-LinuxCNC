"""Probing tab: Z surface with the work probe (register I12). SIM only.

The cycle runs inside LinuxCNC (machine/probing.py). This page shows the
devices, the cycle settings, and then the MEASURED surface separately from the
PROPOSED work offset (PROJECT_PLAN PR2). Only Apply writes the offset, and only
while the setup the measurement depends on (tool, tool length, active system,
G92) is the same as when it was taken. Manual touch-off on the Manual tab
stays available without any device.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from gui.components.widgets import Chip, LengthEntry, Section, big_button, caption, value_label
from gui.unit_state import UnitState
from machine.interface import CommandResult, MachineBackend, MachineSnapshot
from machine.probing import (
    TOOL_SETTER, WORK_PROBE, ProbeSettings, probe_block_reason, proposed_work_z,
)


@dataclass(frozen=True)
class Measurement:
    request_id: str
    trip_z: float               # machine Z (gauge line) at contact
    tool: int
    tlo: float
    wcs: str
    g5x_z: float
    g92_z: float

    def setup_key(self, s: MachineSnapshot) -> tuple:
        return (s.tool, round(s.offsets.tool_length_in, 9), s.active_wcs,
                round(s.offsets.g92[2], 9))

    def same_setup(self, s: MachineSnapshot) -> bool:
        return self.setup_key(s) == (self.tool, round(self.tlo, 9), self.wcs,
                                     round(self.g92_z, 9))


class ProbingTab(QWidget):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.units = units
        self._snap: Optional[MachineSnapshot] = None
        self._request = ""                  # our cycle's request id
        self.measurement: Optional[Measurement] = None
        self._build()
        units.changed.connect(lambda _u: self._render_result())

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(self._build_devices())
        left.addWidget(self._build_settings())
        left.addStretch(1)
        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self._build_cycle())
        right.addWidget(self._build_result())
        right.addStretch(1)
        for lay, stretch in ((left, 2), (right, 3)):
            w = QWidget()
            w.setLayout(lay)
            root.addWidget(w, stretch)

    def _build_devices(self) -> Section:
        sec = Section("Measuring devices  (optional)")
        grid = QGridLayout()
        self.device_chips = {}
        for r, (sid, name) in enumerate(((WORK_PROBE, "Work probe"),
                                         (TOOL_SETTER, "Tool setter"))):
            grid.addWidget(caption(f"{name} ({sid})"), r, 0)
            chip = Chip("", "idle")
            grid.addWidget(chip, r, 1)
            self.device_chips[sid] = chip
        sec.body.addLayout(grid)
        note = caption("Both devices reach LinuxCNC's single probe input. A cycle "
                       "will not start while either one reads contact. The tool setter "
                       "cycle is not built yet. Manual touch-off (Manual tab) never "
                       "needs a device.")
        note.setWordWrap(True)
        sec.body.addWidget(note)
        return sec

    def _build_settings(self) -> Section:
        sec = Section("Cycle settings")
        d = ProbeSettings()
        grid = QGridLayout()
        self.entries = {}
        rows = (("search_in", "Search distance", d.search_in),
                ("fast_in_min", "Fast feed (per minute)", d.fast_in_min),
                ("slow_in_min", "Slow feed (per minute)", d.slow_in_min),
                ("latch_in", "Back-off before the slow pass", d.latch_in),
                ("retract_in", "Retract after contact", d.retract_in))
        for r, (key, label, value) in enumerate(rows):
            grid.addWidget(caption(label), r, 0)
            e = LengthEntry(self.units, value)
            grid.addWidget(e, r, 1)
            self.entries[key] = e
        sec.body.addLayout(grid)
        return sec

    def _build_cycle(self) -> Section:
        sec = Section("Z surface  (work probe in the spindle, straight down)")
        row = QHBoxLayout()
        row.addWidget(caption("Touched surface should read"))
        self.surface = LengthEntry(self.units, 0.0)
        row.addWidget(self.surface)
        self.lbl_wcs = caption("")
        row.addWidget(self.lbl_wcs, 1)
        sec.body.addLayout(row)
        row2 = QHBoxLayout()
        self.chip_ready = Chip("", "idle")
        row2.addWidget(self.chip_ready, 1)
        self.btn_probe = big_button("Probe Z surface")
        self.btn_probe.clicked.connect(self.start_probe)
        row2.addWidget(self.btn_probe)
        sec.body.addLayout(row2)
        how = caption("Fast search down, back off, slow measure, retract. The cycle stops "
                      "at the first contact and aborts with a message if there is none "
                      "within the search distance. Nothing is written until you Apply.")
        how.setWordWrap(True)
        sec.body.addWidget(how)
        return sec

    def _build_result(self) -> Section:
        sec = Section("Result")
        grid = QGridLayout()
        self.lbl_trip = value_label("-")
        self.lbl_now = value_label("-")
        self.lbl_current = value_label("-")
        self.lbl_proposed = value_label("-")
        self.lbl_change = value_label("-")
        for r, (cap, lab) in enumerate((
                ("Measured: contact at machine Z", self.lbl_trip),
                ("Surface reads now (active system)", self.lbl_now),
                ("Work offset Z now", self.lbl_current),
                ("Proposed work offset Z", self.lbl_proposed),
                ("Change", self.lbl_change))):
            grid.addWidget(caption(cap), r, 0)
            grid.addWidget(lab, r, 1)
        sec.body.addLayout(grid)
        row = QHBoxLayout()
        self.chip_result = Chip("No measurement yet", "idle")
        row.addWidget(self.chip_result, 1)
        self.btn_apply = big_button("Apply")
        self.btn_apply.clicked.connect(self.apply)
        row.addWidget(self.btn_apply)
        sec.body.addLayout(row)
        return sec

    # ------------------------------------------------------------- actions
    def _send(self, r: CommandResult) -> CommandResult:
        if r.ok:
            self.message.emit(f"{r.command}: accepted ({r.request_id})", "ok")
        else:
            self.message.emit(f"{r.command}: {r.status.value} - {r.reason} ({r.request_id})",
                              "error")
        return r

    def settings(self) -> ProbeSettings:
        for e in (*self.entries.values(), self.surface):
            e.resolve_before_unit_change()       # take what is typed, unfinished or not
        return ProbeSettings(**{k: e.value_in() for k, e in self.entries.items()})

    def block_reason(self, s: Optional[MachineSnapshot]) -> str:
        if s is None:
            return "no data"
        ini = self.backend.controller_files()
        limits = getattr(ini, "limits", ()) or ()
        z_limits = limits[2] if len(limits) > 2 else None   # mock: checked on send
        return probe_block_reason(s, self.backend.mode, self.backend.probe_config(),
                                  self.settings(), z_limits)

    def start_probe(self) -> Optional[CommandResult]:
        st = self.settings()
        r = self._send(self.backend.probe_cycle("work", st))
        if r.ok:
            self._request = r.request_id
            self.measurement = None
            self.chip_result.set("Probing...", "info")
        return r

    def proposed(self) -> Optional[float]:
        m = self.measurement
        if m is None:
            return None
        return proposed_work_z(m.trip_z, m.tlo, m.g92_z, self.surface.value_in())

    def apply_block_reason(self, s: Optional[MachineSnapshot]) -> str:
        m = self.measurement
        if m is None:
            return "no measurement"
        if s is None or not s.connected:
            return "no link"
        if not m.same_setup(s):
            return "tool, tool length, work system or G92 changed: probe again"
        if s.probe_busy or not s.at_rest:
            return "wait for the machine to stop"
        return ""

    def apply(self) -> Optional[CommandResult]:
        s = self._snap
        why = self.apply_block_reason(s)
        if why:
            self.message.emit(f"Apply refused: {why}", "error")
            return None
        z = self.proposed()
        r = self._send(self.backend.set_work_offset(self.measurement.wcs, {2: z}))
        if r.ok:
            self.chip_result.set(f"Applied: {self.measurement.wcs} Z = "
                                 f"{self.units.length(z)} (machine)", "ok")
            self.measurement = None
        return r

    # ------------------------------------------------------------- updates
    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._snap = s
        cfg = self.backend.probe_config()
        for sid, chip in self.device_chips.items():
            p = s.probes.get(sid)
            if p is None or not p.present:
                chip.set("not installed", "idle")
            elif p.active:
                chip.set("contact", "warn")
            else:
                chip.set("ready, no contact", "ok")
        self.lbl_wcs.setText(f"({s.active_wcs})"
                             + (f"    probe is T{cfg.work_probe_tool}"
                                if cfg.work_probe_tool else ""))
        res = s.probe_result
        if self._request and res is not None and res.request_id == self._request \
                and not s.probe_busy:
            self._request = ""
            if res.ok and len(res.machine_in) == 3:
                o = s.offsets
                self.measurement = Measurement(
                    res.request_id, res.machine_in[2], s.tool, o.tool_length_in,
                    s.active_wcs, o.wcs[o.active_index][2], o.g92[2])
                self.chip_result.set("Measured: check the values, then Apply", "info")
            else:
                self.measurement = None
                self.chip_result.set(f"No measurement: {res.error}", "error")
        busy = s.probe_busy
        why = "probe cycle running" if busy else self.block_reason(s)
        self.chip_ready.set("Ready to probe" if not why else why, "ok" if not why else
                            ("info" if busy else "warn"))
        self.btn_probe.setEnabled(not why)
        apply_why = self.apply_block_reason(s)
        self.btn_apply.setEnabled(not apply_why)
        if self.measurement is not None and apply_why and "changed" in apply_why:
            self.chip_result.set(apply_why, "error")
        self._render_result()

    def _render_result(self) -> None:
        m = self.measurement
        u = self.units
        if m is None:
            for lab in (self.lbl_trip, self.lbl_now, self.lbl_current, self.lbl_proposed,
                        self.lbl_change):
                lab.setText("-")
            return
        z = self.proposed()
        self.lbl_trip.setText(u.length(m.trip_z))
        self.lbl_now.setText(u.length(m.trip_z - m.g5x_z - m.g92_z - m.tlo))
        self.lbl_current.setText(f"{m.wcs}  {u.length(m.g5x_z)}")
        self.lbl_proposed.setText(f"{m.wcs}  {u.length(z)}")
        self.lbl_change.setText(u.length(z - m.g5x_z))
