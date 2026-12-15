"""Forward-only P7 review. No controller or hardware."""
from dataclasses import replace

import pytest

from machine.interface import OperatingMode
from machine.live_backend import LiveBackend
from machine.resume import plan_resume, ResumeError
from tests.backend.test_live_backend import fake_linuxcnc, write_ini
from tests.conftest import ready, run
from tests.logic.test_resume import PROG, TOOLS


@pytest.fixture
def pair(mock, clock, tmp_path):
    idle = ready(mock, clock)
    mod, _, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    mod.SPINDLE_FORWARD, mod.SPINDLE_REVERSE, mod.SPINDLE_OFF = 1, -1, 0
    live = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    live.poll()
    live._snap = replace(idle, mode=OperatingMode.SIM)
    live._cmd.spindle = lambda *args: calls.append(args)
    calls.clear()
    return mock, live, calls


@pytest.mark.parametrize("direction,rpm", [(-1, 12000), (2, 12000), (1, -1), (1, float("nan"))])
def test_direct(pair, direction, rpm):
    mock, live, calls = pair
    for b in (live, mock):
        assert not b.spindle(direction, rpm).ok
    assert not calls


@pytest.mark.parametrize("text", ["M4", "s12000m04", "M 0 4", "M+4.0", "M(ignored)4",
                                  "M[2+2]", "M#1", "M3 S-12000", "G33.1 Z-1 K1",
                                  "M19 R30 P2", "G20\nM4", "O<other> call"])
def test_manual_rejection_before_mode_change(pair, text):
    mock, live, calls = pair
    for b in (live, mock):
        assert not b.mdi(text).ok
    assert not calls


def test_forward_stop_and_comments(pair):
    mock, live, calls = pair
    for b in (live, mock):
        assert b.spindle(1, 12000).ok
        assert b.spindle(0, 0).ok
        assert b.mdi("S12000 M3 (M4 disabled)").ok
        assert b.mdi("M5 ;M4").ok
    assert calls[:2] == [(1, 12000), (0,)]


@pytest.mark.parametrize("text", [PROG.replace("M3", "M4"), PROG.replace("M5", "M04")])
def test_no_reverse_resume(text):
    with pytest.raises(ResumeError, match="forward"):
        plan_resume(text, 12, TOOLS)


def test_mock_program_cannot_run_reverse(mock, clock, tmp_path):
    ready(mock, clock)
    p = tmp_path / "reverse.ngc"
    p.write_text("G20\nS12000 M4\nM2\n")
    assert mock.load_program(str(p)).ok
    mock.panel_buttons(start=True)
    s = run(mock, clock, 0.1)
    assert not mock.run_program(s.pending_start_request).ok


@pytest.mark.parametrize("word", ["S12000 M3.99999", "S-1", "% M4", "M" + "9" * 400])
def test_no_hidden_reverse_or_invalid_speed_in_subset(word):
    from machine.program_subset import scan
    result = scan("G20 G17 G90 G94 G54\n" + word + "\nM2\n")
    assert not result.ok and result.line == 2
