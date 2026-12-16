"""P4.7 program gate (gui/program_gate.py), mirroring tools/test_program_handoff.py.

The mock backend is driven as if it were attached to LinuxCNC in SIM (its mode
is switched and it reports controller files); the interpreter is replaced by a
fake checker so these run offline. The real interpreter is covered by
tests/sim/test_program_check_rs274.py.
"""

import os
import stat
import tempfile
import threading
from dataclasses import replace
from types import SimpleNamespace

import pytest

from gui.program_gate import ProgramGate, stage
from machine.interface import OperatingMode
from machine.program_check import ProgramCheck
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401
from tests.gui.test_run_resume import PROGRAM, press_start, ready_with_program

INI = SimpleNamespace(ini_path="/sim/industry-mill-sim.ini",
                      limits=((0.0, 16.0), (0.0, 12.0), (-3.5, 0.0)),
                      linear_units="inch")


class FakeChecker:
    """Records calls; returns ``result``; can be held to finish later."""

    def __init__(self):
        self.calls = []
        self.result = ProgramCheck(True, ok=True)
        self.hold = None

    def __call__(self, text, ini, tool, tlo, params=None, pose_in=None):
        self.calls.append(text)
        if self.hold is not None:
            self.hold.wait(5)
        return self.result


@pytest.fixture
def staged(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    for key in ("ini_path", "tool_table", "parameter_file"):
        path = tmp_path / key
        path.write_bytes(b"fixture")
        monkeypatch.setattr(INI, key, str(path), raising=False)
    return tmp_path


@pytest.fixture
def checker():
    return FakeChecker()


@pytest.fixture
def sim(win, checker, staged):
    """The main window, its backend presented as SIM with a fake interpreter."""
    b = win.backend
    b.mode = OperatingMode.SIM
    b.controller_files = lambda: INI
    win.gate.checker = checker
    return win


def finish(win, clock):
    """Let the background check complete, then deliver it on a GUI tick."""
    pending = win.gate._pending
    if pending is not None:
        pending[2].result(5)
    step(win, clock, 0.02)


def loaded_and_checked(win, clock, path):
    ready_with_program(win, clock, path)
    assert win.gate.begin_check(win.backend.snapshot) == ""
    finish(win, clock)
    s = win.backend.snapshot
    assert win.gate.start_block_reason(s) == "", win.gate.status(s)


@pytest.fixture
def prog(staged):
    p = staged / "part.ngc"
    p.write_text(PROGRAM)
    return str(p)


# ------------------------------------------------------------------ staging
def test_stage_is_read_only_and_content_addressed(staged):
    p1, d1 = stage(b"G20\nM2\n", "a.ngc")
    p2, d2 = stage(b"G20\nM2\n", "a.ngc")
    p3, d3 = stage(b"G21\nM2\n", "a.ngc")
    assert (p1, d1) == (p2, d2) and p3 != p1 and d3 != d1
    assert not os.stat(p1).st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)
    with open(p1, "rb") as f:
        assert f.read() == b"G20\nM2\n"


def test_loaded_file_is_the_snapshot_not_the_source(sim, clock, prog):
    ready_with_program(sim, clock, prog)
    L = sim.gate.loaded
    assert sim.backend.snapshot.program_file == L.path != prog
    with open(prog, "a") as f:                     # the source changes after loading
        f.write("G0 X9\n")
    with open(L.path) as f:
        assert f.read() == PROGRAM                 # what runs is what was checked


def test_snapshot_folder_is_private_and_refused_if_not_ours(staged, monkeypatch, win):
    from gui import program_gate
    folder = program_gate.stage_dir()
    if hasattr(os, "getuid"):
        assert stat.S_IMODE(os.stat(folder).st_mode) == 0o700
        monkeypatch.setattr(os, "getuid", lambda: os.stat(folder).st_uid + 1)
        r = win.gate.load(b"G20\nM2\n", "x.ngc")
        assert not r.ok and "another user" in r.reason
        assert win.gate.loaded is None


# ----------------------------------------------------------------- identity
@pytest.mark.parametrize("phase", ["before", "pending", "passed", "dispatch"])
def test_tool_source_disagreement_requires_new_check(sim, clock, checker, prog, phase):
    ready_with_program(sim, clock, prog)
    g = sim.gate
    warning = "T1 differs between controller and file"
    if phase != "before":
        assert g.begin_check(sim.backend.snapshot) == ""
        if phase != "pending":
            finish(sim, clock)
            assert g.passed is not None
    original = sim.backend.snapshot
    changed = replace(original, tool_source_warning=warning)
    calls = len(checker.calls)
    if phase == "before":
        assert warning in g.begin_check(changed)
        assert len(checker.calls) == calls
    elif phase == "dispatch":
        assert warning in g.start_block_reason(changed)
    else:
        g.poll(changed)
        assert warning in g.status(changed)[0]
    g.poll(original)
    assert g.passed is None and not g.checking
    assert g.start_block_reason(original)
    assert not any(r.command == "run_program" for _, r, _ in sim.backend.command_log)
    assert g.begin_check(original) == ""
    finish(sim, clock)
    assert g.start_block_reason(sim.backend.snapshot) == ""


def test_pass_allows_start_and_identity_changes_revoke_it(sim, clock, checker, prog):
    loaded_and_checked(sim, clock, prog)
    g, b = sim.gate, sim.backend
    assert "passed" in sim.run.chip_gate.text()
    # setup change: a touch-off revokes the pass
    assert b.touch_off(0, 0.5).ok
    step(sim, clock, 0.05)
    assert "changed since the Check" in g.start_block_reason(b.snapshot)
    # check again, then reload the same bytes: a new load is a new identity
    assert g.begin_check(b.snapshot) == ""
    finish(sim, clock)
    assert g.start_block_reason(b.snapshot) == ""
    assert sim.edit.load_to_controller().ok
    step(sim, clock, 0.05)
    assert "press Check" in g.start_block_reason(b.snapshot)


def test_reconnect_is_a_new_session(sim, clock, prog):
    loaded_and_checked(sim, clock, prog)
    g, b = sim.gate, sim.backend
    session = g.session
    b.disconnect()
    step(sim, clock, 0.05)
    b.reconnect()
    step(sim, clock, 0.05)
    assert g.session == session + 1
    assert g.passed is None


def test_offline_is_never_gated_and_live_is_refused(win, clock, staged, prog):
    ready_with_program(win, clock, prog)
    g, s = win.gate, win.backend.snapshot
    assert g.start_block_reason(s) == ""
    assert "Offline mock" in g.status(s)[0]
    assert g.begin_check(s)                        # no interpreter offline
    win.backend.mode = OperatingMode.LIVE
    assert "not released" in g.start_block_reason(s)


# ----------------------------------------------------------------- outcomes
@pytest.mark.parametrize("result", [
    ProgramCheck(False, ok=False, error="rs274 not found"),
    ProgramCheck(True, ok=False, error="timed out"),
    ProgramCheck(True, ok=False, error="Unknown g code used", error_line=9),
    ProgramCheck(True, ok=True, complete=False),
])
def test_anything_but_a_full_pass_blocks_start(sim, clock, checker, prog, result):
    checker.result = result
    ready_with_program(sim, clock, prog)
    g = sim.gate
    assert g.begin_check(sim.backend.snapshot) == ""
    finish(sim, clock)
    why = g.start_block_reason(sim.backend.snapshot)
    assert why.startswith("Check failed"), why


def test_unsupported_code_fails_the_subset_scan(sim, clock, checker, staged):
    p = staged / "g41.ngc"
    p.write_text(PROGRAM.replace("G0 X0.25 Y0", "G41 D1 G0 X0.25 Y0"))
    ready_with_program(sim, clock, str(p))
    g = sim.gate
    assert g.begin_check(sim.backend.snapshot) == ""
    finish(sim, clock)
    assert g.outcome.check.passed and not g.outcome.subset.ok
    assert g.start_block_reason(sim.backend.snapshot).startswith("Check failed")


def test_out_of_order_completion_is_discarded(sim, clock, checker, prog):
    ready_with_program(sim, clock, prog)
    g, s = sim.gate, sim.backend.snapshot
    checker.hold = threading.Event()
    assert g.begin_check(s) == ""
    first = g._pending
    g.invalidate()                                 # e.g. a newer request
    assert g.begin_check(s) == ""
    checker.hold.set()
    first[2].result(5)
    step(sim, clock, 0.02)
    finish(sim, clock)
    assert g.start_block_reason(sim.backend.snapshot) == ""
    assert len(checker.calls) == 2


def test_setup_change_during_check_is_rejected(sim, clock, checker, prog):
    ready_with_program(sim, clock, prog)
    g, b = sim.gate, sim.backend
    checker.hold = threading.Event()
    assert g.begin_check(b.snapshot) == ""
    assert "still running" in g.start_block_reason(b.snapshot)
    assert b.touch_off(1, 0.25).ok                 # setup changes mid-check
    step(sim, clock, 0.05)
    checker.hold.set()
    finish(sim, clock)
    assert g.passed is None
    assert "setup changed during the check" in g.outcome.summary()


def test_reload_during_check_discards_it(sim, clock, checker, prog):
    ready_with_program(sim, clock, prog)
    g = sim.gate
    checker.hold = threading.Event()
    assert g.begin_check(sim.backend.snapshot) == ""
    pending = g._pending
    assert sim.edit.load_to_controller().ok
    checker.hold.set()
    pending[2].result(5)
    step(sim, clock, 0.05)
    assert g.passed is None and g.outcome is None


def test_run_end_invalidates_the_pass(sim, clock, checker, prog):
    loaded_and_checked(sim, clock, prog)
    g, b = sim.gate, sim.backend
    calls = len(checker.calls)
    press_start(sim, clock)
    assert b.snapshot.program_state.value != "idle"
    assert b.abort().ok
    step(sim, clock, 0.2)
    # The old pass never survives the run end. MVP: the Run tab re-checks the
    # same bytes by itself, so any pass now comes from a new check.
    assert g.passed is None or len(checker.calls) == calls + 1


def test_main_window_start_check_includes_the_gate(sim, clock, prog):
    ready_with_program(sim, clock, prog)
    s = sim.backend.snapshot
    assert "press Check" in sim.gate.start_block_reason(s)
    sim.backend.panel_buttons(start=True)
    step(sim, clock, 0.1)
    sim.backend.panel_buttons(start=False)
    step(sim, clock, 0.1)
    assert sim.backend.snapshot.program_state.value == "idle"


# ------------------------------------------------------------------- resume
def test_resume_loads_through_the_gate_and_checks(sim, clock, checker, prog):
    ready_with_program(sim, clock, prog)
    run, g = sim.run, sim.gate
    run.confirm = lambda plan: True
    run.spin_line.setValue(11)
    plan = run.request_resume()
    assert plan is not None
    assert g.loaded.restart_preamble_lines == len(plan.preamble)
    step(sim, clock, 0.05)
    assert g.checking or g.outcome is not None     # armed resume is checked at once
    finish(sim, clock)
    assert checker.calls[-1] == plan.text
    assert g.start_block_reason(sim.backend.snapshot) == ""
    run.cancel_resume()
    step(sim, clock, 0.05)
    assert g.loaded.name == "part.ngc" and g.passed is None


def test_active_length_must_match_checker_input(sim, clock, checker, prog):
    from machine.interface import ToolEntry

    ready_with_program(sim, clock, prog)
    gate = sim.gate
    original = sim.backend.snapshot
    tool = ToolEntry(1, 1.25, 0.125)

    def sample(length, spindle=1, table=(tool,)):
        return replace(original, tool=spindle, tools=table,
                       offsets=replace(original.offsets, tool_length_in=length))

    assert not gate.check_block_reason(sample(1.25))
    assert not gate.check_block_reason(sample(0))
    for invalid in (sample(1.2), sample(float("nan")), sample(float("inf")),
                    sample(1.25, spindle=0), sample(1.25, table=()),
                    sample(1.25, table=(tool, tool)),
                    sample(1.25, table=(replace(tool, z_offset_in=float("nan")),))):
        assert "length" in gate.begin_check(invalid)
        assert not gate.checking
        assert not checker.calls


def test_length_disagreement_at_dispatch_revokes_pass(sim, clock, prog):
    loaded_and_checked(sim, clock, prog)
    original = sim.backend.snapshot
    changed = replace(original, tool=0,
                      offsets=replace(original.offsets, tool_length_in=1.25))
    assert "length" in sim.gate.start_block_reason(changed)
    assert sim.gate.passed is None
    assert sim.gate.start_block_reason(original)


def test_motion_before_the_run_is_reported_is_not_a_setup_change(sim, clock, prog):
    """Found in the SIM walkthrough: the axes start moving a poll before the
    controller reports the program active, and the Run tab showed "setup or
    program changed since the Check" in red for a run going normally."""
    loaded_and_checked(sim, clock, prog)
    g = sim.gate
    s = sim.backend.snapshot
    moving = replace(s, axes=tuple(replace(a, moving=True) for a in s.axes))
    g.note_started()
    g.poll(moving)
    assert g.passed is not None and g.outcome.check.ok
    g._start_grace_until = 0.0              # no active report within the grace
    g.poll(moving)
    assert g.passed is None and "changed since the Check" in g.outcome.check.error


def test_run_end_rechecks_the_same_program_automatically(sim, clock, checker, prog):
    """MVP: after a run ends the pass is revoked as before, and the Run tab
    checks the same loaded bytes again by itself, so the next part needs only
    Cycle Start (no Check press)."""
    loaded_and_checked(sim, clock, prog)
    g, b = sim.gate, sim.backend
    calls = len(checker.calls)
    press_start(sim, clock)
    assert b.snapshot.program_state.value != "idle"
    assert b.abort().ok
    for _ in range(50):
        step(sim, clock, 0.1)
        if g._pending is not None or g.passed is not None:
            break
    finish(sim, clock)
    assert len(checker.calls) == calls + 1
    assert g.start_block_reason(b.snapshot) == "", g.status(b.snapshot)


def test_running_program_shows_its_check_not_a_setup_change(sim, clock, prog):
    """Walkthrough: during a normal run the Run tab said "setup or program
    changed since the Check" in red, because the pose moves while it runs."""
    loaded_and_checked(sim, clock, prog)
    press_start(sim, clock)
    step(sim, clock, 0.3)
    s = sim.backend.snapshot
    assert s.program_state.value != "idle"
    text, kind = sim.gate.status(s)
    assert kind == "ok" and text.startswith("Running"), text


def test_old_start_refusal_clears_when_the_gate_passes(sim, clock, prog):
    ready_with_program(sim, clock, prog)
    press_start(sim, clock)
    assert sim.run.lbl_start_gate.text().startswith("Start refused")
    assert sim.gate.begin_check(sim.backend.snapshot) == ""
    finish(sim, clock)
    assert sim.run.chip_gate.level == "ok"
    assert sim.run.lbl_start_gate.text() == ""
    assert not any(r.command == "run_program" for _, r, _ in sim.backend.command_log)
    press_start(sim, clock)
    assert sim.run.lbl_start_gate.text() == "Started from line one"
