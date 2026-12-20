"""CAM_TOOL_V1 records vs the tool table (machine/cam_tools.py): advisory, never raises."""

import pytest

from machine.cam_tools import compare, parse_cam_tools
from machine.interface import ToolEntry

# Lines as the Conversational Mill post writes them (its tests/test_post_intent.py).
NGC = """%
; CAM_TOOL_V1 T4 UNIT=mm KIND=spot DIA=6.35 A=90 SRC=explicit
; CAM_TOOL_V1 T1 UNIT=mm KIND=flat DIA=6.35 FL=19.05 N=3 SRC=explicit
; CAM_TOOL_V1 T2 UNIT=inch KIND=untagged DIA=0.5 SRC=untagged
(MSG, Load T1)
T1 M6
M2
%
"""

TABLE = (
    ToolEntry(1, 1.5, 0.25, "[FLAT FL=0.7500 N=3] carbide"),
    ToolEntry(2, 1.2, 0.5, "1/2 end mill"),
    ToolEntry(4, 2.0, 0.25, "[SPOT A=90] spot"),
)


def test_parse_post_lines_to_inch():
    recs = {r.number: r for r in parse_cam_tools(NGC)}
    assert sorted(recs) == [1, 2, 4]
    t1 = recs[1]
    assert t1.usable and t1.unit == "mm" and t1.kind == "flat" and t1.line == 3
    assert t1.dia_in == pytest.approx(0.25)
    assert t1.fields == {"FL": pytest.approx(0.75), "N": 3}
    assert recs[4].fields == {"A": 90}
    assert recs[2].kind == "untagged" and recs[2].fields == {}


def test_matching_table_gives_no_differences():
    assert compare(parse_cam_tools(NGC), TABLE) == []


def test_differences_are_reported_in_record_units():
    table = (ToolEntry(1, 1.5, 0.125, "[BALL] ball"), ToolEntry(2, 1.2, 0.5, "x"),
             ToolEntry(4, 2.0, 0.25, "[SPOT A=120]"))
    diffs = compare(parse_cam_tools(NGC), table)
    fields = {(d.tool, d.field) for d in diffs}
    assert fields == {(1, "diameter"), (1, "type"), (4, "A")}
    dia = next(d for d in diffs if d.field == "diameter")
    assert dia.cam == "6.350 mm" and dia.table == "3.175 mm"


def test_missing_tool_and_retagged_tool():
    table = (ToolEntry(1, 1.5, 0.25, "[FLAT FL=0.7500 N=3]"),
             ToolEntry(2, 1.2, 0.5, "[FLAT]"))
    diffs = {(d.tool, d.field) for d in compare(parse_cam_tools(NGC), table)}
    assert diffs == {(2, "type"), (4, "table")}


@pytest.mark.parametrize("line,why", [
    ("; CAM_TOOL_V2 T1 UNIT=inch KIND=flat SRC=explicit", "not supported"),
    ("; CAM_TOOL_V1 UNIT=inch KIND=flat SRC=explicit", "no tool number"),
    ("; CAM_TOOL_V1 T1 UNIT=ft KIND=flat SRC=explicit", "unit"),
    ("; CAM_TOOL_V1 T1 UNIT=inch KIND=flat DIA=0.2.5 SRC=explicit", "not a number"),
    ("; CAM_TOOL_V1 T1 UNIT=inch KIND=flat DIA=-1 SRC=explicit", "not a number"),
    ("; CAM_TOOL_V1 T1 UNIT=inch KIND=widget SRC=explicit", "tool type"),
    ("; CAM_TOOL_V1 T1 UNIT=inch KIND=flat DIA=0.25 DIA=0.5 SRC=explicit", "twice"),
])
def test_bad_record_is_unavailable_not_an_error(line, why):
    (rec,) = parse_cam_tools(line)
    assert not rec.usable and why in rec.problem
    (diff,) = compare([rec], TABLE)
    assert diff.field == "record" and diff.text.startswith("comparison unavailable")


def test_conflicting_records_collapse_to_one_unavailable_row():
    text = ("; CAM_TOOL_V1 T1 UNIT=inch KIND=flat DIA=0.25 SRC=explicit\n"
            "; CAM_TOOL_V1 T1 UNIT=inch KIND=flat DIA=0.5 SRC=explicit\n"
            "; CAM_TOOL_V1 T1 UNIT=inch KIND=flat DIA=0.25 SRC=explicit\n")
    (rec,) = parse_cam_tools(text)
    assert "conflicting" in rec.problem


def test_no_records_and_junk_input_never_raise():
    assert parse_cam_tools("G0 X0\nM2\n") == []
    assert parse_cam_tools(None) == [] and parse_cam_tools(b"\x00") == []
    assert compare(None, None) == [] and compare([object()], TABLE)[0].field == "record"
