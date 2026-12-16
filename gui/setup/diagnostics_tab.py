"""Diagnostics: read-only I/O register view and the command log.

Every row of the master I/O register is shown by logical ID. Outputs and
motion signals are display-only: there is deliberately no widget that drives
a raw output. Commanded and measured quantities are separate columns.
Independent HAL inspection (halshow/halmeter) stays available outside the GUI.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
from typing import Optional
from uuid import uuid4

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (
    QComboBox, QPushButton,
    QHBoxLayout, QHeaderView, QPlainTextEdit, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)

from gui.components.widgets import Section, caption
from gui.setup.waveforms import WaveformPanel
from machine.interface import CommandResult, Freshness, MachineSnapshot, OperatingMode, PowerState
from machine.signals import REGISTER_REVISION, SIGNALS, Role


WIRING = Path(__file__).resolve().parents[2] / "docs/hardware/schematics/diagnostic-wiring.json"


# Optional offline review artifact built by tools/build_loop_view.py on main.
REPLAY = WIRING.with_name("scale-replay.html")


def _matching_finder():
    """Offer the local finder only when it indexes this exact trace file."""
    path = WIRING.with_name("finder.html")
    try:
        with path.open("rb") as source:
            head = source.read(512)
        digest = sha256(WIRING.read_text(encoding="utf8").encode()).hexdigest()
        if f'<meta name="wiring-sha256" content="{digest}">'.encode() in head:
            return path
    except (OSError, UnicodeError):
        pass
    return None


def _drawing_traces():
    try:
        data = json.loads(WIRING.read_text(encoding="utf8"))
        rev, rows = data["revision"], data["signals"]
        if not isinstance(rev, str) or not rev.strip() or not isinstance(rows, dict):
            return {}
        return {s.id: f"Drawing {rev} · {s.id} · design only, unverified\n{row['text']}"
                for s in SIGNALS if isinstance(row := rows.get(s.id), dict)
                and row.get("signal") == s.name and isinstance(row.get("text"), str)
                and row["text"].strip()}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def _fmt(v) -> str:
    if v is None:
        return "--"
    if isinstance(v, bool):
        return "ON" if v else "off"
    return str(v)


class DiagnosticsTab(QWidget):
    def __init__(self, parent: Optional[QWidget] = None, *, units=None, backend=None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.pages = QTabWidget()
        outer.addWidget(self.pages)
        io_page = QWidget()
        root = QHBoxLayout(io_page)
        reg = Section(f"I/O register revision {REGISTER_REVISION} (read-only, logical IDs)")
        self.table = QTableWidget(len(SIGNALS), 6)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Function", "Dir", "Signal", "Commanded", "Measured / status"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._row = {}
        for r, s in enumerate(SIGNALS):
            self._row[s.id] = r
            for c, v in enumerate((s.id, s.function, s.direction.value, s.name, "", "")):
                self.table.setItem(r, c, QTableWidgetItem(v))
        self.link_note = caption("Not connected: no readings.")
        self.link_note.setWordWrap(True)
        reg.body.addWidget(self.link_note)
        reg.body.addWidget(self.table)
        self._traces = _drawing_traces()
        self.wiring = QPlainTextEdit()
        self.wiring.setReadOnly(True)
        self.wiring.setFixedHeight(116)
        self.wiring.hide()
        reg.body.addWidget(self.wiring)
        self.table.currentCellChanged.connect(self._show_wiring)
        hint = "Select a row for drawing details. " if self._traces else ""
        if self._traces and _matching_finder():
            self.table.cellDoubleClicked.connect(self._open_wiring)
            hint = "Select for details. Double-click for wiring in browser. "
        reg.body.addWidget(caption(hint + "Unknown values read '--' and never count as permissive."))
        if REPLAY.is_file():
            self.replay = QPushButton("Open synthetic XYZ scale recording in browser")
            self.replay.clicked.connect(self._open_recording)
            reg.body.addWidget(self.replay)
        root.addWidget(reg, 3)

        log = Section("Command log (select a row for details)")
        self.log = QTableWidget(0, 5)
        self.log.setHorizontalHeaderLabels(["Time", "Request", "Command", "Result", "Detail"])
        self.log.verticalHeader().setVisible(False)
        self.log.setEditTriggers(QTableWidget.NoEditTriggers)
        self.log.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._missing_rows = 0
        self._log_mode = "unknown"
        self._session = uuid4().hex
        self._transitions = deque(maxlen=512)
        self._discarded = 0
        self._last_status = None
        self._previous_feedback = None
        export = QHBoxLayout()
        self.save_log = QPushButton("Save log")
        self.save_log.setToolTip("Save private command and status history in your home folder")
        self.save_log.clicked.connect(self._save_log)
        export.addWidget(self.save_log)
        self.export_note = caption("")
        self.export_note.setTextFormat(Qt.PlainText)
        self.export_note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.export_note.setWordWrap(True)
        export.addWidget(self.export_note, 1)
        log.body.addLayout(export)
        self.log_warning = caption("")
        self.log_warning.setWordWrap(True)
        self.log_warning.hide()
        log.body.addWidget(self.log_warning)
        log.body.addWidget(self.log)
        self.log_detail = QPlainTextEdit()
        self.log_detail.setReadOnly(True)
        self.log_detail.setAccessibleName("Selected log entry")
        self.log_detail.setFixedHeight(88)
        self.log_detail.hide()
        log.body.addWidget(self.log_detail)
        self.log.currentCellChanged.connect(self._show_entry)
        self.log.cellClicked.connect(self._show_entry)
        right = QVBoxLayout()
        right.addWidget(log, 1)

        hal = Section("HAL: mill-gui pins (read-only, links recorded at attachment)")
        self.following = caption("")
        self.following.setWordWrap(True)
        self.following.hide()
        self.following.setToolTip("LinuxCNC joint status in machine inches. Peak is the controller high mark.")
        hal.body.addWidget(self.following)
        self.hal = QTableWidget(0, 5)
        self.hal.setHorizontalHeaderLabels(["Pin", "Type", "Dir", "At attach", "Value"])
        self.hal.verticalHeader().setVisible(False)
        self.hal.setEditTriggers(QTableWidget.NoEditTriggers)
        self.hal.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.scale_note = caption("")
        self.scale_note.setWordWrap(True)
        self.scale_note.hide()
        hal.body.addWidget(self.scale_note)
        self.capture = QPushButton("Record F09 start")
        self.capture.hide()
        self.capture.setEnabled(False)
        self.capture.clicked.connect(self._request_capture)
        self._endpoint = None
        self._capture_pending = False
        self._previous_sample = None
        self.capture_label = QComboBox()
        self.capture_label.hide()
        self.capture_label.addItem("F09 label (optional)")
        for axis in "XYZ":
            for phase in ("rest", "positive", "negative"):
                self.capture_label.addItem(f"{axis} {phase}", (axis, phase))
        self.capture_label.setToolTip("Label the observation only. No motion is commanded.")
        self._interval_label = None
        capture_row = QHBoxLayout()
        capture_row.addWidget(self.capture_label)
        capture_row.addWidget(self.capture, 1)
        hal.body.addLayout(capture_row)
        hal.body.addWidget(self.hal)
        self.hal_note = caption("No HAL in offline mode: the mock has no pins.")
        self.hal_note.setWordWrap(True)
        hal.body.addWidget(self.hal_note)
        right.addWidget(hal, 1)
        col = QWidget()
        col.setLayout(right)
        root.addWidget(col, 2)
        self.pages.addTab(io_page, "I/O register and log")
        self.waveforms = WaveformPanel(units, backend)
        self.pages.addTab(self.waveforms, "Following error and PID (view only)")

    def _open_recording(self):
        if not REPLAY.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(REPLAY))):
            self.replay.setText("Recording unavailable - retry opening synthetic XYZ trace")

    def _open_wiring(self, row, *_):
        item = self.table.item(row, 0)
        sid = item.text() if item else ""
        if sid not in self._traces:
            return
        self._show_wiring(row)
        path = _matching_finder()
        if path and _drawing_traces().get(sid) == self._traces[sid]:
            url = QUrl.fromLocalFile(str(path))
            url.setFragment("signal=" + sid)
            if QDesktopServices.openUrl(url):
                return
        self.wiring.setPlainText("Wiring finder unavailable or changed.\n" + self._traces[sid])

    def _show_wiring(self, row, *_):
        item = self.table.item(row, 0)
        trace = self._traces.get(item.text(), "") if item else ""
        self.wiring.setPlainText(trace)
        self.wiring.setVisible(bool(trace))

    def _request_capture(self):
        if self._endpoint is None:
            self._interval_label = self.capture_label.currentData()
        self.capture_label.setEnabled(False)
        self._capture_pending = True
        self.capture.setEnabled(False)

    def _sample_scales(self, s):
        # Consume the next poll only. Never poll HAL from a button handler.
        live = s.mode is OperatingMode.LIVE
        self.capture.setVisible(live)
        self.capture_label.setVisible(live)
        pending, self._capture_pending = self._capture_pending, False
        previous = self._previous_sample
        self._previous_sample = (s.sequence, s.timestamp)
        pins = {p.name: p.value for p in s.hal_pins if p.bound}
        counts = [pins.get(axis + "-scale-counts") for axis in "xyz"]
        valid = (live and s.connected and s.freshness is Freshness.FRESH
                 and s.power in (PowerState.OFF, PowerState.ESTOP)
                 and pins.get("mesa-link-trip") == 0
                 and all(type(c) is int and -(2**31) <= c < 2**31 for c in counts))
        if pending or self._endpoint is not None:
            if (not valid or previous is None or s.sequence != previous[0] + 1
                    or not 0 <= s.timestamp - previous[1] <= 0.5 or (pending and not s.at_rest)):
                self._endpoint = None
                self._log_row("-", "F09", "discarded", "Interrupted interval or invalid endpoint")
            elif self._endpoint is not None and any(
                    abs(now - start) >= 2**31
                    for now, start in zip(counts, self._endpoint[1:])):
                # Match the F09 importer even if a later poll returns to range.
                self._endpoint = None
                self._log_row("-", "F09", "discarded", "Possible counter reset or wrap")
            elif pending:
                sample = [s.sequence, *counts]
                if self._endpoint is None:
                    self._endpoint = sample
                else:
                    pair = [self._endpoint, sample]
                    detail = dict(label=self._interval_label, samples=pair) if self._interval_label else pair
                    self._log_row("-", "F09", "interval", json.dumps(detail))
                    self._endpoint = None
            if self._endpoint is None:
                self._interval_label = None
                self.capture_label.setCurrentIndex(0)
        self.capture_label.setEnabled(self._endpoint is None)
        self.capture.setText("Record F09 end" if self._endpoint else "Record F09 start")
        self.capture.setEnabled(valid and s.at_rest)

    def _record_status(self, s: MachineSnapshot) -> bool:
        """Record changes observed by this display, never infer state during an outage."""
        current = s.connected and s.freshness is Freshness.FRESH
        trip = None
        if current and s.mode is OperatingMode.LIVE:
            trip = next((p.value for p in s.hal_pins if p.bound and p.name == "mesa-link-trip"), None)
            trip = bool(trip) if trip in (0, 1) else None
        usable = current and (s.mode is OperatingMode.SIM or trip is False)
        previous = self._previous_feedback
        if self._last_status is None or self._last_status[0] != s.mode.value:
            previous = None
        feedback = None
        if usable:
            feedback = dict(sequence=s.sequence, timestamp=s.timestamp,
                            current_in=[axis.following_error_in for axis in s.axes],
                            peak_in=[axis.following_peak_in for axis in s.axes])
        self._previous_feedback = feedback
        status = (s.mode.value, s.connected, s.freshness.value, s.fault_reason,
                  s.power.value if current else None, s.program_state.value if current else None, trip)
        if status == self._last_status:
            return usable
        if len(self._transitions) == self._transitions.maxlen:
            self._discarded += 1
        self._transitions.append(dict(
            observed_utc=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            after_rows=self.log.rowCount(), sequence=s.sequence, mode=s.mode.value,
            connected=s.connected, freshness=s.freshness.value, reported_reason=s.fault_reason,
            power=status[4], program_state=status[5], mesa_link_trip=trip,
            previous_following=previous, following=feedback))
        self._last_status = status
        return usable

    def _save_log(self) -> None:
        """Export display history only. No poll or controller request."""
        keys = ("local_time", "request", "command", "result", "detail")
        try:
            rows = [dict(zip(keys, (self.log.item(i, c).text() for c in range(5))))
                    for i in range(self.log.rowCount())]
            data = json.dumps(dict(exported=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                                   mode_at_export=self._log_mode, display_session=self._session,
                                   status_changes=list(self._transitions),
                                   discarded_status_changes=self._discarded,
                                   missing_rows=self._missing_rows, rows=rows),
                              indent=2, ensure_ascii=False)
            folder = Path.home() / "Industry Mill Logs"
            folder.mkdir(mode=0o700, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=folder,
                                             prefix=time.strftime("mill-%Y%m%d-%H%M%S-"),
                                             suffix=".json", delete=False) as out:
                out.write(data)
        except (OSError, RuntimeError, ValueError, AttributeError) as exc:
            self.export_note.setText(f"Log save failed: {exc}")
            return
        loss = f" ({self._discarded} older status changes omitted)" if self._discarded else ""
        self.export_note.setText(f"Saved {len(rows)} rows{loss} to {out.name}")

    def _show_entry(self, row: int, *_args) -> None:
        cells = [self.log.item(row, c) for c in range(5)]
        if any(cell is None for cell in cells):
            self.log_detail.hide()
            return
        stamp, request, command, result, detail = (cell.text() for cell in cells)
        self.log_detail.setPlainText(f"{stamp}  {request}  {command}  {result}\n{detail}")
        self.log_detail.show()

    def add_command(self, res: CommandResult, args: str) -> None:
        detail = " ".join(x for x in (args, res.reason) if x)
        self._log_row(res.request_id, res.command, res.status.value, detail)

    def add_controller_message(self, text: str) -> None:
        """A message the controller reported on its own (LinuxCNC error
        channel, or the mock's equivalent). It has no request ID: an accepted
        command can still fail inside the controller, and this row is where
        that shows up next to it."""
        self._log_row("-", "controller", "message", text)

    def _log_row(self, request: str, command: str, result: str, detail: str) -> None:
        r = self.log.rowCount()
        try:
            self.log.insertRow(r)
            fields = (time.strftime("%H:%M:%S"), request, command, result, detail)
            for c, v in enumerate(fields):
                self.log.setItem(r, c, QTableWidgetItem(v))
        except Exception:  # noqa: BLE001 - a row failure must not interrupt polling
            if self.log.rowCount() > r:
                self.log.removeRow(r)
            self._missing_rows += 1
            last = "controller message" if request == "-" else f"{request} ({result})"
            self.log_warning.setText(
                f"Log incomplete. Missing rows: {self._missing_rows}. Last missing: {last}.")
            self.log_warning.show()
            return
        self.log.scrollToBottom()

    def _update_hal(self, pins: tuple, *, stale=False, connected=True,
                    mode=OperatingMode.OFFLINE) -> None:
        prefix = "Stale snapshot. " if stale else ""
        self.scale_note.setVisible(mode is OperatingMode.LIVE)
        if mode is OperatingMode.LIVE:
            data = {p.name: p.value for p in pins if p.bound}
            trip = data.get("mesa-link-trip")
            if not connected or stale or trip is None:
                text = "Scale counts unavailable"
            elif trip:
                text = "Mesa link fault latched. Scale counts unavailable"
            else:
                text = "Raw scale counts    " + "    ".join(
                    f"{axis.upper()} {_fmt(data.get(axis + '-scale-counts'))}"
                    for axis in "xyz")
                if self._endpoint is not None:
                    text += "\nSince start (counts): " + "  ".join(
                        f"{axis.upper()} {data[axis + '-scale-counts'] - start:+d}"
                        for axis, start in zip("xyz", self._endpoint[1:]))
            self.scale_note.setText(text)
        if self.hal.rowCount() != len(pins):
            self.hal.setRowCount(len(pins))
            for r in range(len(pins)):
                for c in range(5):
                    self.hal.setItem(r, c, QTableWidgetItem(""))
        unbound = 0
        for r, p in enumerate(pins):
            unbound += not p.bound
            value = _fmt(p.value) if p.bound else "--"
            if p.name.endswith(("-pos-cmd", "-pos-fb", "-pulse-estimate")):
                # joint motor-pos-cmd/fb are motor coordinates (home and motor offsets
                # included), not the machine DRO: compare these rows with each other only.
                value = (f"{p.value:+.6f} in motor" if connected and not stale and p.bound
                         and p.value is not None else "--")
            if stale and value != "--":
                value = f"stale: {value}"
            for c, v in enumerate((p.name, p.type.lower(), p.direction.lower(),
                                   "linked" if p.bound else "NOT LINKED", value)):
                if self.hal.item(r, c).text() != v:
                    self.hal.item(r, c).setText(v)
        if not pins:
            if mode is OperatingMode.OFFLINE:
                note = "No HAL in offline mode: the mock has no pins."
            elif not connected:
                note = "Disconnected. No HAL readings."
            else:
                note = "No HAL pins reported."
            self.hal_note.setText(prefix + note)
        elif unbound:
            self.hal_note.setText(prefix + f"{unbound} pin(s) have no matching HAL signal.")
        elif any(pin.value is None for pin in pins):
            self.hal_note.setText(prefix + "Pins linked. Some readings unavailable.")
        else:
            self.hal_note.setText(prefix + "Every pin is linked to the HAL signal of the same name.")

    def update_snapshot(self, s: MachineSnapshot) -> None:
        """Rebuild every row from this snapshot alone.

        A row the snapshot does not report reads '--' rather than keeping an
        older reading. Disconnected: everything clears. Stale link: the last
        readings are labelled stale except axis position pins, which clear.
        """
        self._log_mode = s.mode.value
        self.waveforms.update_snapshot(s)
        usable = self._record_status(s)
        self._sample_scales(s)
        have_data = s.connected and s.freshness is not Freshness.MISSING
        stale = have_data and s.freshness is Freshness.STALE
        self.following.setVisible(s.mode is not OperatingMode.OFFLINE)
        if usable:
            def pair(axis):
                err, peak = axis.following_error_in, axis.following_peak_in
                current = "--" if err is None else f"{err:+.6f}"
                high = "--" if peak is None else f"{peak:.6f}"
                return f"{current} / {high}"

            self.following.setText("Following error / peak (in)   " + "   ".join(
                f"{name} {pair(axis)}" for name, axis in zip("XYZ", s.axes)))
        else:
            self.following.setText("Following error unavailable")
        self._update_hal(s.hal_pins if have_data else (), stale=stale,
                         connected=s.connected, mode=s.mode)
        for m in s.messages:
            self.add_controller_message(m)
        rows: dict = {}
        if have_data:
            for sid, st in s.statuses.items():
                rows[sid] = ("", st.describe())
            for sid, pr in s.probes.items():
                rows[sid] = ("", "not installed" if not pr.present
                             else "unavailable" if pr.active is None
                             else ("triggered" if pr.active else "present"))
            for sid, d in s.diagnostics.items():
                rows[sid] = (f"{_fmt(d.commanded)} {d.units}".strip(), _fmt(d.measured))
            p = s.panel
            for i, sid in enumerate(("P00", "P01", "P02")):
                rows[sid] = ("", f"{p.wheel_counts[i]} counts")
            rows["P03"] = ("", "--" if p.feed.requested is None else f"{p.feed.requested:.0%}")
            rows["P04"] = ("", "--" if p.spindle.requested is None else f"{p.spindle.requested:.0%}")
            rows["P05"] = ("", f"code {p.rapid_code}" + ("" if p.rapid.valid else " INVALID"))
            rows["P06"] = ("", "--" if p.knob_detent is None else f"detent {p.knob_detent}")
            rows["I10"] = ("", "pressed" if p.start_pressed else "released")
            rows["I11"] = ("", "pressed" if p.pause_pressed else "released")
            if s.mode is not OperatingMode.OFFLINE:
                # Backend defaults keep panel types stable. Zero and released
                # are readings only when the corresponding input is available.
                readable = {pin.name for pin in s.hal_pins
                            if pin.bound and pin.value is not None}
                for sig in SIGNALS:
                    if (sig.role in (Role.PANEL_BUTTON, Role.PANEL_ANALOG)
                            and sig.name not in readable):
                        rows.pop(sig.id, None)
        if have_data and s.panel.knob_state == "absent":
            for sid in ("P00", "P01", "P02", "P06"):
                rows[sid] = ("", "not fitted")
            for sid in ("P03", "P04", "P05"):
                if sid in rows and rows[sid][1] != "--":
                    rows[sid] = ("", "fixed " + rows[sid][1])
        old_requests = {sid for sid, channel in (
            ("P03", s.panel.feed), ("P04", s.panel.spindle), ("P05", s.panel.rapid)
        ) if channel.stale}
        for sid in self._row:
            commanded, measured = rows.get(sid, ("", "--"))
            if stale and commanded and commanded != "--":
                commanded = f"stale: {commanded}"
            if (stale or sid in old_requests) and measured != "--":
                measured = f"stale: {measured}"
            self._set(sid, commanded, measured)
        if not s.connected:
            self.link_note.setText("Not connected: no readings. Rows read '--' until "
                                   "the next connected snapshot.")
        elif not have_data:
            self.link_note.setText("Machine data missing. No readings available.")
        elif stale:
            self.link_note.setText(f"Machine data {s.freshness.value}: readings shown are "
                                   "the last received and may be out of date.")
        else:
            self.link_note.setText(f"Connected, snapshot {s.sequence}.")

    def _set(self, sid: str, commanded: str, measured: str) -> None:
        r = self._row.get(sid)
        if r is None:
            return
        if self.table.item(r, 4).text() != commanded:
            self.table.item(r, 4).setText(commanded)
        if self.table.item(r, 5).text() != measured:
            self.table.item(r, 5).setText(measured)
