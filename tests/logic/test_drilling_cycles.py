"""Native drilling cycles G73/G81/G82/G83 (Jacob, 2026-12-17: the CAM emits
native cycles). Preview/mock expansion, subset rules and guided resume at any
hole. tests/sim/test_cycles_sim.py compares the expansion with LinuxCNC's."""

import pytest

from machine.gcode_sim import CYCLE_DELTA_IN, read_program
from machine.program_subset import scan
from machine.resume import ResumeError, plan_resume

HEAD = "G20 G17 G90 G94 G54 {mode}\nT1 M6\nG43 H1\nS10000 M3\nG0 X0 Y0 Z0.5\nF8\n"


def prog(body, mode="G98"):
    return HEAD.format(mode=mode) + body + "\nG80\nG0 Z1\nM5\nM2\n"


def moves(text):
    out = []
    for b in read_program(text):
        assert not b.unsupported, (b.line, b.unsupported)
        out += [(m.kind, tuple(round(v, 6) for v in m.end)) for m in b.moves]
    return out


def hole(text, line):
    b = read_program(text)[line - 1]
    return [(m.kind, tuple(round(v, 6) for v in m.end)) for m in b.moves]


def test_g81_g98_returns_to_the_start_height_and_repeats_on_xy_lines():
    t = prog("G81 X1 Y1 Z-0.25 R0.1\nX2")
    assert hole(t, 7) == [("rapid", (1, 1, 0.5)), ("rapid", (1, 1, 0.1)),
                          ("feed", (1, 1, -0.25)), ("rapid", (1, 1, 0.5))]
    assert hole(t, 8) == [("rapid", (2, 1, 0.5)), ("rapid", (2, 1, 0.1)),
                          ("feed", (2, 1, -0.25)), ("rapid", (2, 1, 0.5))]


def test_g99_returns_to_r_and_starts_below_r_by_rising_first():
    t = HEAD.format(mode="G99").replace("Z0.5", "Z0.05") + "G81 X1 Y1 Z-0.2 R0.1\nG80\nM2\n"
    assert hole(t, 7) == [("rapid", (0, 0, 0.1)), ("rapid", (1, 1, 0.1)),
                          ("feed", (1, 1, -0.2)), ("rapid", (1, 1, 0.1))]


def test_g83_pecks_back_to_r_and_rapids_to_just_above_the_last_depth():
    t = prog("G83 X1 Y1 Z-0.25 R0.1 Q0.1")
    d = CYCLE_DELTA_IN
    assert hole(t, 7) == [
        ("rapid", (1, 1, 0.5)), ("rapid", (1, 1, 0.1)),
        ("feed", (1, 1, 0.0)), ("rapid", (1, 1, 0.1)), ("rapid", (1, 1, d)),
        ("feed", (1, 1, -0.1)), ("rapid", (1, 1, 0.1)), ("rapid", (1, 1, round(-0.1 + d, 6))),
        ("feed", (1, 1, -0.2)), ("rapid", (1, 1, 0.1)), ("rapid", (1, 1, round(-0.2 + d, 6))),
        ("feed", (1, 1, -0.25)), ("rapid", (1, 1, 0.5))]


def test_g73_breaks_chips_with_a_small_back_off():
    t = prog("G73 X1 Y1 Z-0.2 R0.1 Q0.15", mode="G99")
    d = CYCLE_DELTA_IN
    assert hole(t, 7) == [
        ("rapid", (1, 1, 0.5)), ("rapid", (1, 1, 0.1)),
        ("feed", (1, 1, -0.05)), ("rapid", (1, 1, round(-0.05 + d, 6))),
        ("feed", (1, 1, -0.2)), ("rapid", (1, 1, 0.1))]


def test_g82_records_its_dwell_and_metric_values_convert():
    t = prog("G82 X1 Y1 Z-0.25 R0.1 P0.5")
    b = read_program(t)[6]
    assert b.cycle == 82 and b.cycle_dwell_s == 0.5 and b.dwell_s is None
    m = "G21 G17 G90 G94 G54 G98\nG0 X0 Y0 Z12.7\nF200\nG81 X25.4 Y0 Z-2.54 R2.54\nG80\nM2\n"
    assert hole(m, 4)[-2:] == [("feed", (1, 0, -0.1)), ("rapid", (1, 0, 0.5))]


@pytest.mark.parametrize("body", [
    "G81 X1 Y1 Z-0.25 R0.1\nX2\nY2",
    "G83 X1 Y1 Z-0.25 R0.1 Q0.1\nX2",
    "G73 X1 Y1 Z-0.25 R0.1 Q0.05",
    "G82 X1 Y1 Z-0.25 R0.1 P0.5\nX2 Y2",
])
def test_cycles_inside_the_subset(body):
    assert scan(prog(body), {1}).ok
    assert moves(prog(body))


@pytest.mark.parametrize("body, why", [
    ("G81 X1 Y1 Z-0.25", "needs R"),
    ("G81 X1 Y1 R0.1", "needs Z"),
    ("G81 Z-0.25 R0.1", "needs X or Y"),
    ("G81 X1 Y1 Z0.25 R0.1", "R is below"),
    ("G83 X1 Y1 Z-0.25 R0.1", "positive Q"),
    ("G81 X1 Y1 Z-0.25 R0.1 Q0.1", "Q word with G81"),
    ("G82 X1 Y1 Z-0.25 R0.1", "dwell P"),
    ("G81 X1 Y1 Z-0.25 R0.1 L3", "L word"),
    ("G81 X1 Y1 Z-0.25 R0.1\nX2 Z-0.3", "only X/Y"),
    ("G81 X1 Y1 Z-0.25 R0.1\nG98 X2", "only X/Y"),
    ("G81 X1 Y1 Z-0.25 R0.1 M8", "carries M"),
    ("G85 X1 Y1 Z-0.25 R0.1", "G85 is outside"),
    ("G0 X1 R0.1", "R word outside"),
])
def test_cycles_outside_the_subset(body, why):
    r = scan(prog(body), {1})
    assert not r.ok and any(why in p for _, p in r.problems), r.problems


def test_cycle_needs_an_explicit_retract_mode():
    r = scan(prog("G81 X1 Y1 Z-0.25 R0.1", mode=""), {1})
    assert not r.ok and "G98 or G99" in r.reason


class _Tool:
    pass


@pytest.mark.parametrize("mode", ["G98", "G99"])
def test_resume_at_any_hole_restores_the_cycle(mode):
    t = prog("G83 X1 Y1 Z-0.25 R0.1 Q0.1\nX2\nY2", mode=mode)
    for line in (8, 9):
        p = plan_resume(t, line, {1: _Tool()}, current_tool=1, tlo_active=True)
        assert scan(p.text, {1}, restart_preamble_lines=len(p.preamble), spindle_tool=1).ok
        assert any(mode in s for s in p.preamble)
        first = p.body[0]
        assert first.startswith("G83 Z-0.25 R0.1 Q0.1 ") and first.endswith(t.splitlines()[line - 1])
        assert "drilling cycle" in p.summary[-1]
        clear = "0.5" if mode == "G98" else "0.1"
        assert p.preamble[-1] == f"G1 Z{clear} F8"
        # The restart draws the same holes as the source from that line on.
        src = [m for b in read_program(t)[line - 1:] for m in b.moves if b.cycle]
        res = [m for b in read_program(p.text)[len(p.preamble):] for m in b.moves if b.cycle]
        assert [m.end for m in res] == [m.end for m in src]


def test_resume_on_the_cycle_line_itself_needs_no_restore():
    t = prog("G82 X1 Y1 Z-0.25 R0.1 P0.5\nX2")
    p = plan_resume(t, 7, {1: _Tool()}, current_tool=1, tlo_active=True)
    assert p.body[0] == "G82 X1 Y1 Z-0.25 R0.1 P0.5"


def test_resume_refuses_a_cycle_without_its_retract_mode():
    t = prog("G81 X1 Y1 Z-0.25 R0.1\nX2", mode="")
    with pytest.raises(ResumeError, match="G98/G99"):
        plan_resume(t, 8, {1: _Tool()}, current_tool=1, tlo_active=True)



def test_offline_mock_runs_a_cycle_program_to_the_end(mock, clock, tmp_path):
    from tests.backend.test_mock_backend import _start, ready
    from machine.interface import ProgramState
    from tests.conftest import run
    ready(mock, clock)
    p = tmp_path / "drill.ngc"
    p.write_text("G20 G17 G90 G94 G54 G98\nG0 X1 Y1 Z-1\nF20\n"
                 "G83 X2 Y2 Z-1.6 R-1.4 Q0.1\nX3\nG82 X4 Z-1.5 R-1.4 P0.2\nG80\nM2\n")
    assert mock.load_program(str(p)).ok
    _start(mock, clock)
    s = run(mock, clock, 30)
    assert not any("not simulated" in m.text for m in s.messages), s.messages
    assert [a.machine_in for a in s.axes] == pytest.approx([4, 2, -1])
    assert s.program_state is ProgramState.IDLE
