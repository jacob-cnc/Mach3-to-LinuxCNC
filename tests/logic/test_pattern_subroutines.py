"""CAM pattern subroutines (Jacob 2026-12-17 "parameter subroutine is okay";
CAM Q8): oN sub/endsub with X[#1+n] Y[#2+n], oN call [dx] [dy]. Subset,
preview, offline mock and Run from line all read the expanded program."""

import pytest

from machine.gcode_sim import read_program
from machine.program_subset import forward_problem, scan
from machine.resume import ResumeError, plan_resume
from machine.subroutines import flatten

HEAD = "G20 G17 G90 G94 G54\nT1 M6\nG43 H1\nS10000 M3\nG0 X0 Y0 Z0.5 F8\nG1 Z0.4\n"   # lines 1-6
SUB = ("o100 sub\n"                                  # 7
       "G0 Z0.5\n"                                   # 8
       "X[#1+1.25] Y[#2-0.5]\n"                      # 9
       "G1 Z-0.1\n"                                  # 10
       "G3 X[#1+1.25] Y[#2-0.5] Z-0.2 I-0.125 J0\n"  # 11 single-turn helix
       "G1 X[#1+2]\n"                                # 12
       "G0 Z0.5\n"                                   # 13
       "o100 endsub\n")                              # 14
CALLS = "o100 call [0] [0]\no100 call [0.1] [-3]\no100 call [2] [0]\n"   # 15-17
TAIL = "M5\nM2\n"                                    # 18-19
PROG = HEAD + SUB + CALLS + TAIL


def inline(dx, dy):
    return (f"G0 Z0.5\nX{1.25 + dx:g} Y{-0.5 + dy:g}\nG1 Z-0.1\n"
            f"G3 X{1.25 + dx:g} Y{-0.5 + dy:g} Z-0.2 I-0.125 J0\nG1 X{2 + dx:g}\nG0 Z0.5\n")


def ends(text):
    out = []
    for b in read_program(text):
        assert not b.unsupported, (b.line, b.unsupported)
        out += [(m.kind, tuple(round(v, 9) for v in m.end)) for m in b.moves]
    return out


def test_expansion_matches_the_same_moves_written_out():
    flat = flatten(PROG)
    assert not flat.problems and flat.calls == [15, 16, 17] and flat.subs == {100: (7, 14)}
    assert "X1.35 Y-3.5" in flat.lines[flat.first_index(16) + 1]
    literal = HEAD + inline(0, 0) + inline(0.1, -3) + inline(2, 0) + TAIL
    assert ends(PROG) == ends(literal)
    # each expanded move keeps its line in the subroutine
    assert {b.line for b in read_program(PROG) if b.moves} == {5, 6, 8, 9, 10, 11, 12, 13}


def test_pattern_program_is_inside_the_subset():
    r = scan(PROG, {1})
    assert r.ok, r.problems
    assert forward_problem(PROG) == ""


@pytest.mark.parametrize("text,line,why", [
    ("o99 sub\nG0 Z1\no99 endsub\no99 call [0] [0]\n", 1, "start at o100"),
    ("o100 sub\nG0 Z1\no100 endsub\no100 call [1]\n", 4, "exactly two"),
    ("o100 sub\nG0 Z1\no100 endsub\no100 call\n", 4, "exactly two"),
    ("o100 call [0] [0]\no100 sub\nG0 Z1\no100 endsub\n", 1, "before o100 sub"),
    ("o100 sub\nG0 Z1\no100 endsub\no100 call [1] [2] [3]\n", 4, "exactly two"),
    ("o100 sub\nG0 X[#2+1]\no100 endsub\n", 2, "X uses #1"),
    ("o100 sub\nG0 Z[#1+1]\no100 endsub\n", 2, "only X[#1+n]"),
    ("o100 sub\nG0 X[#1*2]\no100 endsub\n", 2, "only X[#1+n]"),
    ("o100 sub\nG0 X[#1+1] I[#1]\no100 endsub\n", 2, "only X[#1+n]"),
    ("o100 sub\no101 sub\no101 endsub\no100 endsub\n", 2, "inside a subroutine"),
    ("o100 sub\nG0 Z1\n", 1, "no endsub"),
    ("o100 sub\nG0 Z1\no100 endsub\no100 sub\nG0 Z1\no100 endsub\n", 4, "defined twice"),
    ("o100 if [1]\no100 endif\n", 1, "other than a pattern subroutine"),
    ("o100 endsub\n", 1, "without o100 sub"),
])
def test_pattern_rules(text, line, why):
    r = scan(HEAD + text, {1})
    assert not r.ok
    assert any(n == line + 6 and why in w for n, w in r.problems), r.problems


def test_expressions_outside_a_subroutine_stay_refused():
    r = scan(HEAD + "G0 X[1+1]\n", {1})
    assert not r.ok and r.line == 7 and "expressions" in r.reason


def test_problem_inside_the_body_reports_the_body_line():
    bad = PROG.replace("G1 X[#1+2]", "G18 G1 X[#1+2]")
    r = scan(bad, {1})
    assert not r.ok and r.line == 12


class _Tool:
    pass


def test_resume_at_a_call_copies_the_definition_and_runs_the_same_moves():
    p = plan_resume(PROG, 16, {1: _Tool()}, current_tool=1, tlo_active=True)
    assert p.defs[0] == "o100 sub" and p.defs[-1] == "o100 endsub"
    assert p.body[0] == "o100 call [0.1] [-3]"
    assert p.text.startswith("o100 sub\n")
    assert scan(p.text, {1}, restart_preamble_lines=p.header_lines, spindle_tool=1).ok
    # the preamble starts from where the first instance ended
    assert p.preamble[-4:-2] == ("G0 X2 Y-0.5", "G0 Z0.6")
    assert p.source_line(1) == 7 and p.source_line(3) == 9
    assert p.source_line(p.header_lines + 1) == 16
    assert p.source_line(len(p.defs) + 1) is None
    full = ends(PROG)
    resumed = ends(p.text)
    assert resumed[-12:] == full[-12:]          # both remaining instances
    assert any("Pattern subroutine" in s for s in p.summary)


def test_resume_after_the_calls_and_at_top_level_lines():
    p = plan_resume(PROG, 18, {1: _Tool()}, current_tool=1, tlo_active=True)
    assert p.defs and p.body[0] == "M5"
    p = plan_resume(PROG, 6, {1: _Tool()}, current_tool=1, tlo_active=True)
    assert not p.defs and p.body[1] == "o100 sub"     # still defined in the body


@pytest.mark.parametrize("line", [7, 9, 14])
def test_resume_inside_the_subroutine_is_refused(line):
    with pytest.raises(ResumeError, match="inside pattern subroutine o100"):
        plan_resume(PROG, line, {1: _Tool()}, current_tool=1, tlo_active=True)


def test_offline_mock_runs_a_pattern_program_to_the_end(mock, clock, tmp_path):
    from tests.backend.test_mock_backend import _start, ready
    from machine.interface import ProgramState
    from tests.conftest import run
    ready(mock, clock)
    p = tmp_path / "pattern.ngc"
    p.write_text("G20 G17 G90 G94 G54\nG0 X1 Y1 Z-1\nF40\n"
                 "o100 sub\nG0 X[#1+1] Y[#2+1]\nG1 Z-1.2\nG0 Z-1\no100 endsub\n"
                 "o100 call [0] [0]\no100 call [1] [0.5]\nM2\n")
    assert mock.load_program(str(p)).ok
    _start(mock, clock)
    s = run(mock, clock, 30)
    assert not any("not simulated" in m.text for m in s.messages), s.messages
    assert [a.machine_in for a in s.axes] == pytest.approx([2, 1.5, -1])
    assert s.program_state is ProgramState.IDLE
