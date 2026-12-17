"""Mill side of the live link to Conversational Mill (CAM).

The contract is the CAM's ``convmill.link`` package, vendored pinned in
``convmill/`` (see convmill/VENDORED.md; design Q9 in the CAM repo's
agent-sync/claude-cam.md). The mill GUI listens on 127.0.0.1 and publishes
the endpoint file; CAM connects.

What the mill does on the link, and nothing else:

* **snapshot** - on request and whenever it changes: machine id and units,
  interpreter state, the controller's tool table (as tool.tbl text), the
  loaded program and what Edit shows.
* **open_for_review** - CAM offers a generated file. The mill rechecks the
  file's sha256 against the offered digest, refuses while a program is
  active, keeps unsaved Edit changes (refuses instead), checks the target
  and the mill's program subset, asks the operator, and answers exactly
  once. Accepting only opens the file in Edit for review: it never loads,
  checks with the controller or starts anything (A8).
* **focus** - raise the mill window. The Edit tab's Conversational button
  calls ``open_cam()``: focus CAM when it is connected, else start it.

Starting CAM: the command line is INI [DISPLAY] CONVERSATIONAL_CAM, else the
program the operator located once (remembered), else ``convmill --from-mill``
when that console script is on PATH, else the operator is asked to locate
"Conversational Mill.exe". It starts detached, without a shell, and is not
started again while a start is pending (LAUNCH_WAIT_S for CAM's hello).

Callbacks from the link's reader threads are moved to the GUI thread with a
queued Qt signal.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import logging
import os
import shlex
import shutil
import subprocess
import sys
import time
from typing import Callable, Optional

from PyQt5.QtCore import QObject, QSettings, Qt, pyqtSignal
from PyQt5.QtWidgets import QFileDialog, QMessageBox

from convmill.link import transport
from convmill.link.peer import MillServer
from machine.cycle import ProgramState
from machine.linuxcnc_files import format_tool_table
from machine.program_subset import scan

logger = logging.getLogger(__name__)

MACHINE_ID = "industry-mill-3040"
APP_VERSION = "0.1.0"
POST = "linuxcnc"
FACTORY_PROFILES = ("factory-3040-linuxcnc",)   # exact ids, for offers without machine_id
_INTERP = {ProgramState.RUNNING: "running", ProgramState.PAUSED: "paused",
           ProgramState.STEP_WAIT: "paused", ProgramState.IDLE: "idle"}
ACTIVE = (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT)
LAUNCH_WAIT_S = 20.0
CAM_ARG = "--from-mill"
CONSOLE_SCRIPT = "convmill"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def target_matches(target: dict) -> bool:
    """CAM binds a program to this mill with the snapshot's machine_id (CAM
    a77bfdc; extra key, link v1 minor addition), which user copies of the
    profile keep. An offer without it must name an exact mapped factory
    profile (Codex Q9 review). The post must be LinuxCNC either way."""
    if target.get("post") != POST:
        return False
    if "machine_id" in target:
        return target["machine_id"] == MACHINE_ID
    return target.get("profile_id") in FACTORY_PROFILES


class MillLink(QObject):
    """Owns the MillServer. ``window`` is the MainWindow (backend, edit, gate)."""

    received = pyqtSignal(object, object)     # (connection, message), any thread
    changed = pyqtSignal(str)                 # "connected" / "offline: why"

    def __init__(self, window, endpoint: Optional[str] = None,
                 confirm: Optional[Callable[[dict, str], bool]] = None) -> None:
        super().__init__(window)
        self.window = window
        self.endpoint = endpoint
        self.confirm = confirm or self._ask_operator
        self.server: Optional[MillServer] = None
        self.state = "off"
        self._last_sent: Optional[dict] = None
        self._reviewing = False
        self._launch_at: Optional[float] = None
        self.clock = time.monotonic
        self.locate = self._locate_dialog        # () -> path or "" (tests replace it)
        self.popen = subprocess.Popen
        self.settings = QSettings(QSettings.IniFormat, QSettings.UserScope,
                                  "Industry Mill 3040", "Conversational", self)
        self.received.connect(self._on_message, Qt.QueuedConnection)
        self.changed.connect(self._on_changed, Qt.QueuedConnection)

    # ------------------------------------------------------------ lifecycle
    def start(self) -> Optional[int]:
        try:
            self.server = MillServer(
                "Industry Mill 3040", APP_VERSION,
                on_message=lambda conn, msg: self.received.emit(conn, msg),
                on_connect=lambda conn: self.changed.emit("connected"),
                on_disconnect=lambda why: self.changed.emit(f"offline: {why}"),
                endpoint=self.endpoint)
            port = self.server.start()
        except OSError as e:          # no link is not a machine fault
            logger.warning("CAM link not started: %s", e)
            self.server = None
            self.state = f"off: {e}"
            return None
        self.state = "listening"
        return port

    def stop(self) -> None:
        if self.server is not None:
            self.server.stop()
            self.server = None
        self.state = "off"

    @property
    def connected(self) -> bool:
        s = self.server
        return s is not None and s.conn is not None and s.conn.open

    def _send(self, kind: str, body: dict, re=None) -> bool:
        if not self.connected:
            return False
        try:
            self.server.send(kind, body, re)
            return True
        except (transport.LinkClosed, OSError, ValueError) as e:
            logger.info("CAM link send %s failed: %s", kind, e)
            return False

    def _on_changed(self, state: str) -> None:
        self.state = state
        if state == "connected":
            self._launch_at = None
            self._last_sent = None          # CAM asks; the next tick also sends
            self.window.show_message("Conversational Mill connected")
        else:
            self.window.show_message(f"Conversational Mill disconnected ({state[9:]})")

    def focus_cam(self) -> bool:
        """Ask CAM to come to the front (False when it is not connected)."""
        return self._send("focus", {})

    # ------------------------------------------------------------ launch
    def cam_command(self) -> Optional[list]:
        ini = getattr(self.window.backend, "_ini", None)
        line = getattr(ini, "cam_command", "") or ""
        if line:
            return shlex.split(line, posix=os.name != "nt")
        saved = str(self.settings.value("camProgram", "") or "")
        if saved and os.path.isfile(saved):
            return [saved, CAM_ARG]
        if shutil.which(CONSOLE_SCRIPT):
            return [CONSOLE_SCRIPT, CAM_ARG]
        return None

    def open_cam(self) -> str:
        """The Conversational button. Returns what happened, for the message line."""
        if self.connected:
            self.focus_cam()
            return "Conversational Mill brought to the front"
        now = self.clock()
        if self._launch_at is not None and now - self._launch_at < LAUNCH_WAIT_S:
            return "Conversational Mill is starting"
        args = self.cam_command()
        if args is None:
            found = self.locate()
            if not found:
                return "Conversational Mill not found: nothing started"
            self.settings.setValue("camProgram", found)
            args = [found, CAM_ARG]
        kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
              "stderr": subprocess.DEVNULL, "close_fds": True}
        if sys.platform.startswith("win"):
            kw["creationflags"] = (getattr(subprocess, "DETACHED_PROCESS", 0)
                                   | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        else:
            kw["start_new_session"] = True
        try:
            self.popen(args, **kw)
        except OSError as e:
            return f"Could not start Conversational Mill: {e}"
        self._launch_at = now
        return "Starting Conversational Mill"

    def _locate_dialog(self) -> str:
        path, _ = QFileDialog.getOpenFileName(
            self.window, "Locate Conversational Mill", "",
            "Programs (*.exe);;All files (*)" if os.name == "nt" else "All files (*)")
        return path

    # ------------------------------------------------------------ snapshot
    def snapshot(self) -> dict:
        w = self.window
        s = getattr(w.backend, "snapshot", None)
        interp = "unknown"
        tool_table = None
        if s is not None and s.connected:
            interp = _INTERP.get(s.program_state, "unknown")
            text = format_tool_table(list(s.tools), {}) if s.tools else ""
            if text:
                ini = getattr(w.backend, "_ini", None)
                tool_table = {"text": text, "digest": _sha(text.encode("utf-8")),
                              "path": getattr(ini, "tool_table", "") or ""}
        loaded = w.gate.loaded
        program = {"path": loaded.path, "digest": loaded.digest} if loaded else None
        edit = None
        if w.edit.path:
            data = w.edit._saved_bytes or b""
            edit = {"path": os.path.abspath(w.edit.path), "digest": _sha(data),
                    "dirty": w.edit.text() != w.edit._saved_text}
        return {"machine_id": MACHINE_ID, "machine_units": "inch", "interp": interp,
                "tool_table": tool_table, "program": program, "edit": edit,
                "taken_at": _now()}

    def tick(self) -> None:
        """Called from the window's poll: send a snapshot when it changed."""
        if not self.connected:
            return
        body = self.snapshot()
        key = {k: v for k, v in body.items() if k != "taken_at"}
        if key != self._last_sent and self._send("snapshot", body):
            self._last_sent = key

    # ------------------------------------------------------------ messages
    def _on_message(self, conn, msg: dict) -> None:
        if self.server is None or conn is not self.server.conn:
            return                              # an old or replaced connection
        kind, body = msg["kind"], msg["body"]
        if kind == "request_snapshot":
            snap = self.snapshot()
            if self._send("snapshot", snap, re=msg["seq"]):
                self._last_sent = {k: v for k, v in snap.items() if k != "taken_at"}
        elif kind == "focus":
            self.raise_window()
        elif kind == "open_for_review":
            result = self.review(body)
            self._send("review_result", result, re=msg["seq"])
            self.window.show_message(result["message"],
                                     "ok" if result["outcome"] == "accepted" else "warn")
            self.tick()

    def raise_window(self) -> None:
        w = self.window
        if w.isMinimized():
            w.showNormal()
        w.show()
        w.raise_()
        w.activateWindow()

    # ------------------------------------------------------------ review
    def review(self, body: dict) -> dict:
        """The one answer to an open_for_review (also usable without a link)."""
        prog = body["program"]
        path = prog["path"]

        def no(reason: str, text: str) -> dict:
            return {"request": body["request"], "outcome": "rejected", "accepted": None,
                    "reason": reason, "message": text}

        if self._reviewing:
            return no("busy", "Another program offer is waiting for the operator.")
        w = self.window
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError as e:
            return no("unreadable", f"Cannot read the program: {e}")
        digest = _sha(data)
        if digest != prog["digest"]:
            return no("stale", "The file changed after Conversational Mill offered it. "
                               "Generate it again.")
        s = getattr(w.backend, "snapshot", None)
        if s is not None and s.program_state in ACTIVE:
            return no("busy", "A program is running or paused. Offer it again when the "
                              "machine is idle.")
        if w.edit.text() != w.edit._saved_text:
            return no("unsaved_edit", "Edit has unsaved changes. They were kept. Save or "
                                      "discard them, then send again.")
        target = body["target"]
        if not target_matches(target):
            return no("target_mismatch", f"The program is for {target['profile_id'] or '?'} "
                                         f"({target['post'] or '?'}), not this 3040 "
                                         "LinuxCNC mill.")
        text = data.decode("utf-8", errors="replace")
        tools = {t.number for t in s.tools} if s is not None and s.connected else None
        sub = scan(text, tools)
        if not sub.ok:
            return no("unsupported", sub.summary())
        self._reviewing = True
        try:
            ok = self.confirm(body, os.path.basename(path))
        finally:
            self._reviewing = False
        # The operator may have taken a while: the file and Edit must still be
        # what was checked.
        try:
            with open(path, "rb") as fh:
                again = fh.read()
        except OSError as e:
            return no("unreadable", f"Cannot read the program: {e}")
        if not ok:
            return no("declined", "The operator declined the program.")
        s = getattr(w.backend, "snapshot", None)
        if s is not None and s.program_state in ACTIVE:
            return no("busy", "A program started while waiting for the operator.")
        if _sha(again) != digest:
            return no("stale", "The file changed while waiting for the operator. "
                               "Generate it again.")
        if w.edit.text() != w.edit._saved_text:
            return no("unsaved_edit", "Edit has unsaved changes. They were kept.")
        if not w.edit.open_file(path):
            return no("unreadable", "Edit could not open the program.")
        if _sha(w.edit._saved_bytes or b"") != digest:
            return no("stale", "The file changed while it was opened. Generate it again.")
        return {"request": body["request"], "outcome": "accepted",
                "accepted": {"path": os.path.abspath(path), "digest": digest},
                "reason": None,
                "message": f"Opened {os.path.basename(path)} in Edit for review. "
                           "Not loaded: check and load it from Edit."}

    def _ask_operator(self, body: dict, name: str) -> bool:
        prog = body["program"]
        box = QMessageBox(self.window)
        box.setWindowTitle("Program from Conversational Mill")
        box.setIcon(QMessageBox.Question)
        box.setText(f"Open {name} (revision {prog['revision']}, {prog['units']}) in Edit "
                    "for review?")
        box.setInformativeText("It is only opened in Edit. Nothing is loaded or started.")
        box.setStandardButtons(QMessageBox.Open | QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Open)
        self.raise_window()
        return box.exec_() == QMessageBox.Open
