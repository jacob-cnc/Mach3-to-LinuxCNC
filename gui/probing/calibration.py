"""Work probe calibration (PR2, SIM): tip diameter on a ring, length on a plane.

Codex's PR2 decision (2026-12-15): a ring of known ID for the effective tip
diameter with repeated centred passes, a known Z plane for the length. The
measured values are shown apart from the proposal, the proposal is written to
the probe's tool table entry only on an explicit Apply to the unchanged setup,
and a failure, an abort or a change of context discards everything pending.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QGridLayout, QHBoxLayout

from gui.components.widgets import Chip, LengthEntry, Section, big_button, caption, value_label
from gui.unit_state import UnitState
from machine.interface import CommandResult, MachineBackend, MachineSnapshot, ToolEntry, link_block_reason
from machine.probing import (
    BORE, CAL_PASSES, ProbeSettings, TipCalibration, probe_block_reason,
    probe_length_from_plane, ring_id_problem, tip_calibration,
)


@dataclass(frozen=True)
class CalContext:
    """What a calibration depends on; any change discards it."""
    tool: int
    tlo: float
    wcs: str
    g5x: tuple
    g92: tuple

    @classmethod
    def of(cls, s: MachineSnapshot) -> "CalContext":
        o = s.offsets
        return cls(s.tool, round(o.tool_length_in, 9), s.active_wcs,
                   tuple(round(v, 9) for v in o.wcs[o.active_index]),
                   tuple(round(v, 9) for v in o.g92))


class CalibrationPanel(QObject):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState,
                 settings: Callable[[], ProbeSettings], settings_pending: Callable[[], bool]) -> None:
        super().__init__()
        self.backend = backend
        self.units = units
        self.settings = settings
        self.settings_pending = settings_pending
        self._snap: Optional[MachineSnapshot] = None
        self._request = ""
        self._kind = ""                         # "tip" or "length" while running
        self._passes: list = []
        self._ring = 0.0
        self._plane = 0.0
        self._ctx: Optional[CalContext] = None
        self.tip: Optional[TipCalibration] = None
        self.length: Optional[tuple] = None     # (trip Z, plane Z, proposed length)
        self.section = self._build()

    # ------------------------------------------------------------------ UI
    def _build(self) -> Section:
        sec = Section("Work probe calibration  (ring gauge and a known plane)")
        grid = QGridLayout()
        grid.addWidget(caption("Ring gauge ID"), 0, 0)
        self.ring_id = LengthEntry(self.units, 1.0)
        grid.addWidget(self.ring_id, 0, 1)
        self.btn_tip = big_button(f"Calibrate tip ({CAL_PASSES} passes)")
        self.btn_tip.clicked.connect(self.start_tip)
        grid.addWidget(self.btn_tip, 0, 2)
        grid.addWidget(caption("Known plane reads Z"), 1, 0)
        self.plane = LengthEntry(self.units, 0.0)
        grid.addWidget(self.plane, 1, 1)
        self.btn_length = big_button("Calibrate length")
        self.btn_length.clicked.connect(self.start_length)
        grid.addWidget(self.btn_length, 1, 2)
        self.lbl_measured = value_label("-")
        self.lbl_proposed = value_label("-")
        self.lbl_table = value_label("-")
        self.caps = []
        for r, lab in enumerate((self.lbl_measured, self.lbl_proposed, self.lbl_table), 2):
            c = caption("")
            self.caps.append(c)
            grid.addWidget(c, r, 0)
            grid.addWidget(lab, r, 1, 1, 2)
        sec.body.addLayout(grid)
        row = QHBoxLayout()
        self.chip = Chip("Not calibrated in this session", "idle")
        row.addWidget(self.chip, 1)
        self.btn_apply = big_button("Apply to probe")
        self.btn_apply.clicked.connect(self.apply)
        row.addWidget(self.btn_apply)
        sec.body.addLayout(row)
        return sec

    # ------------------------------------------------------------- actions
    def _cfg(self):
        return self.backend.probe_config()

    def _block(self, s: Optional[MachineSnapshot], kind: str) -> str:
        if s is None:
            return "no data"
        if self._request:
            return "calibration running"
        if self.settings_pending():
            return "Finish editing probe settings"
        ini = self.backend.controller_files()
        limits = getattr(ini, "limits", ()) or None
        return probe_block_reason(s, self.backend.mode, self._cfg(), self.settings(),
                                  limits, kind)

    def tip_block_reason(self, s) -> str:
        if self.ring_id.edit.isModified():
            return "Finish editing the ring diameter"
        return ring_id_problem(self.ring_id.value_in()) or self._block(s, BORE)

    def length_block_reason(self, s) -> str:
        if self.plane.edit.isModified():
            return "Finish editing the plane height"
        return self._block(s, "z_down")

    def _send(self, kind: str) -> Optional[CommandResult]:
        r = self.backend.probe_cycle(kind, self.settings())
        self.message.emit(f"{r.command}: {'accepted' if r.ok else r.reason} "
                          f"({r.request_id})", "ok" if r.ok else "error")
        if r.ok:
            self._request = r.request_id
        else:
            self._discard(f"Calibration stopped: {r.reason}")
        return r

    def _discard(self, why: str, kind: str = "error") -> None:
        self._request, self._kind, self._passes = "", "", []
        self.tip = self.length = None
        self._ctx = None
        self.chip.set(why, kind)

    def start_tip(self) -> Optional[CommandResult]:
        s = self._snap
        why = self.tip_block_reason(s)
        if why:
            self.message.emit(f"Tip calibration refused: {why}", "error")
            return None
        self._discard("Pass 1: centring in the ring...", "info")
        self._kind, self._ring, self._ctx = "tip", self.ring_id.value_in(), CalContext.of(s)
        self._pass_settings = self.settings()
        return self._send(BORE)

    def start_length(self) -> Optional[CommandResult]:
        s = self._snap
        why = self.length_block_reason(s)
        if why:
            self.message.emit(f"Length calibration refused: {why}", "error")
            return None
        self.plane.resolve_before_unit_change()
        self._discard("Touching the plane...", "info")
        self._kind, self._plane, self._ctx = "length", self.plane.value_in(), CalContext.of(s)
        return self._send("z_down")

    def _reference_change(self) -> str:
        if self._kind == "tip" or self.tip is not None:
            field, expected, name = self.ring_id, self._ring, "Ring diameter"
        elif self._kind == "length" or self.length is not None:
            field, expected, name = self.plane, self._plane, "Plane height"
        else:
            return ""
        if field.edit.isModified() or field.value_in() != expected:
            return f"{name} changed. Repeat calibration."
        return ""

    def apply_block_reason(self, s: Optional[MachineSnapshot]) -> str:
        if self.tip is None and self.length is None:
            return "no calibration"
        if s is None or not s.connected:
            return "no link"
        if self._ctx is None or CalContext.of(s) != self._ctx:
            return "tool, length, work system or G92 changed: calibrate again"
        if s.probe_busy or not s.at_rest:
            return "wait for the machine to stop"
        if self.tip is not None and self.tip.problem():
            return self.tip.problem()
        return self._reference_change()

    def apply(self) -> Optional[CommandResult]:
        s = self._snap
        why = self.apply_block_reason(s)
        if why:
            self.message.emit(f"Apply refused: {why}", "error")
            return None
        n = self._cfg().work_probe_tool
        old = next((t for t in s.tools if t.number == n), ToolEntry(n))
        if self.tip is not None:
            entry = ToolEntry(n, old.z_offset_in, self.tip.proposed, old.comment)
            text = f"T{n} tip diameter set to {self.units.length(self.tip.proposed)}"
        else:
            entry = ToolEntry(n, self.length[2], old.diameter_in, old.comment)
            text = f"T{n} length set to {self.units.length(self.length[2])}"
        text += f" {self.units.suffix}"
        r = self.backend.set_tool(entry)
        self.message.emit(f"{r.command}: {'accepted' if r.ok else r.reason}",
                          "ok" if r.ok else "error")
        if r.ok:
            if self.length is not None:
                g43 = self.backend.mdi(f"G43 H{n}")
                if not g43.ok:
                    self._discard(text + ". G43 unconfirmed. Check before probing", "warn")
                    return r
            self._discard(text, "ok")
        return r

    # ------------------------------------------------------------- updates
    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._snap = s
        unavailable = link_block_reason(s)
        if unavailable and self._ctx is not None:
            self._discard(f"{unavailable}: calibration discarded")
        if self._ctx is not None and CalContext.of(s) != self._ctx and not s.probe_busy \
                and (self._request or self.tip or self.length):
            self._discard("Setup changed: calibration discarded")
        # Invalidate the proposal or remaining passes, leaving any active move alone.
        if self._ctx is not None and (why := self._reference_change()):
            self._discard(why)
        res = s.probe_result
        if self._request and res is not None and res.request_id == self._request \
                and not s.probe_busy:
            self._request = ""
            self._on_result(s, res)
        busy = s.probe_busy
        for btn, why in ((self.btn_tip, self.tip_block_reason(s)),
                         (self.btn_length, self.length_block_reason(s))):
            btn.setEnabled(not why and not busy)
        self.btn_apply.setEnabled(not self.apply_block_reason(s))
        self._render()

    def _on_result(self, s: MachineSnapshot, res) -> None:
        if not res.ok:
            self._discard(f"Calibration discarded: {res.error}")
            return
        if self._kind == "tip":
            if len(res.contacts) != 4:
                self._discard("Calibration discarded: no bore result")
                return
            if self.settings_pending() or self.settings() != self._pass_settings:
                self._discard("Probe settings changed. Restart ring calibration.")
                return
            self._passes.append(res.contacts)
            if len(self._passes) < CAL_PASSES:
                self.chip.set(f"Pass {len(self._passes) + 1} of {CAL_PASSES}...", "info")
                self._send(BORE)
                return
            self.tip = tip_calibration(self._ring, self._passes)
            why = self.tip.problem()
            self.chip.set(why or "Measured: review, then Apply to probe",
                          "warn" if why else "info")
        elif self._kind == "length" and len(res.machine_in) == 3:
            o = s.offsets
            trip = res.machine_in[2]
            self.length = (trip, self._plane, probe_length_from_plane(
                trip, self._plane, o.wcs[o.active_index][2], o.g92[2]))
            self.chip.set("Measured: review, then Apply to probe", "info")
        self._kind = ""

    def _render(self) -> None:
        u = self.units
        n = self._cfg().work_probe_tool
        s = self._snap
        old = next((t for t in s.tools if t.number == n), None) if s else None
        if self.tip is not None:
            t = self.tip
            caps = ("Effective tip, centred passes", "Proposed tip diameter",
                    f"T{n} diameter now")
            vals = ("  ".join(u.length(e) for e in t.estimates)
                    + f"   (spread {u.length(t.spread, sign=False)})",
                    u.length(t.proposed), "-" if old is None else u.length(old.diameter_in))
        elif self.length is not None:
            trip, plane, length = self.length
            caps = ("Contact: machine Z (gauge line)", "Proposed probe length",
                    f"T{n} length now")
            vals = (f"{u.length(trip)}  on the plane at Z {u.length(plane)}",
                    u.length(length), "-" if old is None else u.length(old.z_offset_in))
        else:
            caps = ("Measured", "Proposed", f"T{n} now" if n else "Probe tool")
            vals = ("-", "-", "-")
        for c, text in zip(self.caps, caps):
            c.setText(text)
        for lab, text in zip((self.lbl_measured, self.lbl_proposed, self.lbl_table), vals):
            lab.setText(text)
