"""Live link to Conversational Mill (CAM Q9): the mill side against the
vendored CAM client. Opening for review never loads or starts anything."""

import hashlib
import threading
import time

import pytest
from PyQt5.QtWidgets import QApplication

from convmill.link.peer import CamClient
from gui.cam_link import MillLink
from machine.cycle import ProgramState
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401

GOOD = "G20 G17 G90 G94 G54\nT1 M6\nG43 H1\nS10000 M3\nG0 X0 Y0 Z0.5\nG1 Z0 F10\nM5\nM2\n"


class Cam:
    def __init__(self, endpoint):
        self.msgs, self.states = [], []
        self.lock = threading.Lock()
        self.client = CamClient("test", self._msg, self._state, endpoint=endpoint, retry=0.05)

    def _msg(self, m):
        with self.lock:
            self.msgs.append(m)

    def _state(self, s, detail):
        with self.lock:
            self.states.append(s)

    def kinds(self, kind):
        with self.lock:
            return [m for m in self.msgs if m["kind"] == kind]


def pump(pred, win=None, clock=None, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        QApplication.processEvents()
        if win is not None:
            step(win, clock, 0.02)
        if pred():
            return
        time.sleep(0.01)
    raise AssertionError("timed out")


@pytest.fixture
def linked(win, clock, tmp_path):
    answers = []
    link = MillLink(win, endpoint=str(tmp_path / "link" / "mill.json"),
                    confirm=lambda body, name: answers.pop(0) if answers else True)
    win.cam_link = link
    assert link.start()
    cam = Cam(link.server.endpoint)
    cam.client.start()
    pump(lambda: cam.kinds("snapshot"), win, clock)
    yield link, cam, answers
    cam.client.stop()
    link.stop()


def offer(cam, path, digest=None, profile="factory-3040-linuxcnc", post="linuxcnc"):
    data = open(path, "rb").read()
    body = {"request": f"r{len(cam.msgs)}",
            "program": {"path": str(path), "digest": digest or hashlib.sha256(data).hexdigest(),
                        "revision": 3, "units": "inch"},
            "job": {"path": "/jobs/bracket.cmj", "identity": "abc"},
            "target": {"profile_id": profile, "profile_identity": "x", "post": post},
            "restart_candidates": [], "restart_omitted": False}
    before = len(cam.kinds("review_result"))
    cam.client.send("open_for_review", body)
    return body, before


def result(cam, before, win, clock):
    pump(lambda: len(cam.kinds("review_result")) > before, win, clock)
    return cam.kinds("review_result")[-1]["body"]


def test_snapshot_carries_tools_units_and_state(linked, win, clock, tmp_path):
    link, cam, _ = linked
    snap = cam.kinds("snapshot")[-1]["body"]
    assert snap["machine_units"] == "inch" and snap["machine_id"] == "industry-mill-3040"
    assert snap["interp"] in ("idle", "unknown") and snap["program"] is None
    table = snap["tool_table"]
    assert table and table["text"].startswith("T") and \
        table["digest"] == hashlib.sha256(table["text"].encode()).hexdigest()
    # a changed tool table is pushed without being asked
    from machine.interface import ToolEntry
    n = len(cam.kinds("snapshot"))
    assert win.backend.set_tool(ToolEntry(7, 1.5, 0.125, "[DRILL A=118] #30")).ok
    pump(lambda: len(cam.kinds("snapshot")) > n, win, clock)
    assert "T7 " in cam.kinds("snapshot")[-1]["body"]["tool_table"]["text"]


def test_accepted_offer_opens_in_edit_and_loads_nothing(linked, win, clock, tmp_path):
    link, cam, _ = linked
    p = tmp_path / "bracket.ngc"
    p.write_text(GOOD)
    loaded_before = win.gate.loaded
    body, before = offer(cam, p)
    res = result(cam, before, win, clock)
    assert res["outcome"] == "accepted" and res["request"] == body["request"]
    assert res["accepted"]["digest"] == body["program"]["digest"]
    assert win.edit.path == str(p) and win.edit.text() == GOOD
    assert win.gate.loaded is loaded_before                  # never loaded
    assert win.backend.snapshot.program_state is not ProgramState.RUNNING
    pump(lambda: (cam.kinds("snapshot")[-1]["body"]["edit"] or {}).get("path") == str(p),
         win, clock)


@pytest.mark.parametrize("case,reason", [
    ("stale", "stale"), ("unsaved", "unsaved_edit"), ("declined", "declined"),
    ("unsupported", "unsupported"), ("target", "target_mismatch"), ("missing", "unreadable"),
])
def test_refusals(linked, win, clock, tmp_path, case, reason):
    link, cam, answers = linked
    p = tmp_path / "offer.ngc"
    p.write_text(GOOD.replace("G0 X0", "G18 G0 X0") if case == "unsupported" else GOOD)
    if case == "unsaved":
        win.edit.set_text("G0 X1 (operator draft)\n")
    if case == "declined":
        answers.append(False)
    kw = {}
    if case == "stale":
        kw["digest"] = "0" * 64
    if case == "target":
        kw["post"] = "grbl"
    body, before = offer(cam, p, **kw)
    if case == "missing":
        p.unlink()
    res = result(cam, before, win, clock)
    assert res["outcome"] == "rejected" and res["reason"] == reason, res
    assert res["accepted"] is None and res["message"]
    if case == "unsaved":
        assert win.edit.text() == "G0 X1 (operator draft)\n"     # kept
    else:
        assert win.edit.path != str(p)


def test_busy_while_a_program_runs(win, clock, tmp_path):
    from tests.gui.test_run_resume import PROGRAM, press_start, ready_with_program
    part = tmp_path / "part.ngc"
    part.write_text(PROGRAM)
    ready_with_program(win, clock, str(part))
    press_start(win, clock)
    assert win.backend.snapshot.program_state is ProgramState.RUNNING
    link = MillLink(win, confirm=lambda b, n: pytest.fail("never asked"))
    p = tmp_path / "offer.ngc"
    p.write_text(GOOD)
    body = {"request": "r1", "program": {"path": str(p), "digest": hashlib.sha256(
        GOOD.encode()).hexdigest(), "revision": 1, "units": "inch"},
        "target": {"profile_id": "factory-3040-linuxcnc", "profile_identity": "", "post": "linuxcnc"}}
    assert link.review(body)["reason"] == "busy"


def test_focus_raises_the_mill_and_mill_can_focus_cam(linked, win, clock):
    link, cam, _ = linked
    raised = []
    link.raise_window = lambda: raised.append(True)
    cam.client.send("focus", {})
    pump(lambda: raised, win, clock)
    assert link.focus_cam()
    pump(lambda: cam.kinds("focus"), win, clock)


def test_wrong_secret_never_reaches_the_mill(linked, win, clock, tmp_path):
    import json
    link, cam, _ = linked
    ep = json.loads(open(link.server.endpoint).read())
    ep["secret"] = "ab" * 32
    fake = tmp_path / "fake.json"
    fake.write_text(json.dumps(ep))
    intruder = Cam(str(fake))
    intruder.client.start()
    time.sleep(0.3)
    QApplication.processEvents()
    assert not intruder.msgs and link.connected      # the real CAM is still the peer
    intruder.client.stop()


def test_target_match_rules():
    from gui.cam_link import target_matches
    assert target_matches({"profile_id": "factory-3040-linuxcnc", "profile_identity": "",
                           "post": "linuxcnc"})
    # without machine_id only exact factory ids (Codex Q9 review)
    for pid in ("profile_9f3a", "factory-3040-grbl", "my-3040-copy"):
        assert not target_matches({"profile_id": pid, "profile_identity": "d1",
                                   "post": "linuxcnc"})
    assert not target_matches({"profile_id": "factory-3040-linuxcnc", "profile_identity": "d",
                               "post": "grbl"})
    named = {"profile_id": "profile_9f3a", "profile_identity": "d1", "post": "linuxcnc"}
    assert target_matches({**named, "machine_id": "industry-mill-3040"})
    assert not target_matches({**named, "machine_id": "lathe"})
    assert not target_matches({**named, "machine_id": "industry-mill-3040", "post": "grbl"})


def test_conversational_button_starts_cam_once_then_focuses(win, clock, tmp_path, monkeypatch):
    link = MillLink(win, endpoint=str(tmp_path / "ep.json"))
    win.cam_link = link
    monkeypatch.setattr("gui.cam_link.shutil.which", lambda name: None)
    link.settings.remove("camProgram")
    started, now = [], [100.0]
    link.popen = lambda args, **kw: started.append((args, kw))
    link.clock = lambda: now[0]
    link.locate = lambda: ""                                   # operator cancels
    assert "not found" in link.open_cam() and not started
    exe = tmp_path / "Conversational Mill.exe"
    exe.write_text("")
    link.locate = lambda: str(exe)
    win.edit.buttons["cam"].click()
    assert started and started[0][0] == [str(exe), "--from-mill"]
    assert "shell" not in started[0][1]
    link.locate = lambda: pytest.fail("remembered")
    assert link.open_cam() == "Conversational Mill is starting" and len(started) == 1
    now[0] += 21                                               # no hello: allow a retry
    assert link.open_cam() == "Starting Conversational Mill" and len(started) == 2
    assert started[1][0] == [str(exe), "--from-mill"]          # from the saved setting
    link.settings.remove("camProgram")


def test_ini_command_wins_and_connected_cam_is_focused(linked, win, clock, monkeypatch):
    from machine.linuxcnc_files import IniFiles
    link, cam, _ = linked
    assert link.open_cam() == "Conversational Mill brought to the front"
    pump(lambda: cam.kinds("focus"), win, clock)
    monkeypatch.setattr(win.backend, "_ini", IniFiles(cam_command="/opt/cam/convmill --from-mill"),
                        raising=False)
    assert link.cam_command() == ["/opt/cam/convmill", "--from-mill"]


def test_button_without_a_link_says_so(win):
    msgs = []
    win.edit.message.connect(lambda t, lvl: msgs.append(t))
    win.edit.buttons["cam"].click()
    assert msgs and "link is off" in msgs[-1]


def test_ini_display_key_is_read(tmp_path):
    from machine.linuxcnc_files import read_ini
    ini = tmp_path / "mill.ini"
    ini.write_text("[DISPLAY]\nCONVERSATIONAL_CAM = convmill --from-mill\n")
    assert read_ini(str(ini)).cam_command == "convmill --from-mill"


def test_busy_is_rechecked_after_the_operator_answers(win, clock, tmp_path, monkeypatch):
    from dataclasses import replace
    p = tmp_path / "offer.ngc"
    p.write_text(GOOD)
    snap = win.backend.snapshot
    running = replace(snap, program_state=ProgramState.RUNNING)

    def confirm(body, name):
        monkeypatch.setattr(type(win.backend), "snapshot", property(lambda self: running))
        return True
    link = MillLink(win, confirm=confirm)
    body = {"request": "r1", "program": {"path": str(p), "digest": hashlib.sha256(
        GOOD.encode()).hexdigest(), "revision": 1, "units": "inch"},
        "target": {"profile_id": "x", "profile_identity": "", "post": "linuxcnc",
                   "machine_id": "industry-mill-3040"}}
    res = link.review(body)
    assert res["reason"] == "busy" and win.edit.path != str(p)
