"""Offline tool-table persistence in a temporary directory only."""
import os

import pytest

from machine.interface import ToolEntry, tool_entry_problem
from machine.linuxcnc_files import format_tool_table, parse_tool_table, write_atomically
from machine.units import MM_PER_INCH


def test_reopen_metric_dimensions_and_preserve_other_tool(tmp_path):
    path = tmp_path / "tool.tbl"
    path.write_text("T7 P13 X0.010 Y-0.020 D0.1250001 Z-0.12345678 ;fixture\n")
    original = parse_tool_table(path.read_text())[7]
    metric = ToolEntry(2, -12.34 / MM_PER_INCH, 3.2 / MM_PER_INCH, "metric")
    entries = [ToolEntry(7, original.z_in, original.diameter_in, original.comment), metric]
    for _ in range(3):
        before = parse_tool_table(path.read_text())
        write_atomically(str(path), format_tool_table(entries, before))
        after = parse_tool_table(path.read_text())
        assert after[7] == original
        assert after[2].z_in == metric.z_offset_in
        assert after[2].diameter_in == metric.diameter_in
        entries = [ToolEntry(t.number, t.z_in, t.diameter_in, t.comment)
                   for t in after.values()]
    write_atomically(str(path), format_tool_table([entries[-1]], after))
    assert parse_tool_table(path.read_text()) == {7: original}


def test_failed_replace_preserves_original(tmp_path, monkeypatch):
    path = tmp_path / "tool.tbl"
    original = b"T1 P1 Z0 D0\n"
    path.write_bytes(original)

    def fail(src, dst):
        raise PermissionError("simulated locked file")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(PermissionError):
        write_atomically(str(path), "T2 P2 Z0 D0\n")
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("separator", list("\x00\v\f\x1c\x1d\x1e\x85\u2028\u2029"))
def test_comment_cannot_split_a_tool_record(separator):
    assert tool_entry_problem(ToolEntry(1, comment="first" + separator + "second"))


def test_dimension_spelling_and_small_values():
    text = format_tool_table([ToolEntry(1, 1.0, 0.125), ToolEntry(2, -1e-8, 1e-7)], {})
    assert text.splitlines()[0] == "T1 P1 D0.125000 Z+1.000000"
    assert text.splitlines()[1] == "T2 P2 D0.0000001 Z-0.00000001"


def test_edit_preserves_order_comments_and_other_spelling():
    from machine.linuxcnc_files import edit_tool_record
    start = "; T3 P9 reference\nT3  P9  D.25 Z1 ;kept\n\n"
    tail = "; end of list"
    source = start + "T1 P7 X.25 Z1 D.2 ;old\n" + tail
    updated = edit_tool_record(source, 1, ToolEntry(1, 2, 0.25, "new"))
    assert updated == start + "T1 P7 X.25 D0.250000 Z+2.000000 ;new\n" + tail
    assert edit_tool_record(updated, 1, None) == start + tail
    appended = edit_tool_record(source, 4, ToolEntry(4, 1, 0.25, "added"))
    assert appended.startswith(source + "\nT4 P4 ")
    assert set(parse_tool_table(appended)) == {1, 3, 4}


def test_delete_refuses_ambiguous_unrelated_record():
    from machine.linuxcnc_files import edit_tool_record
    with pytest.raises(ValueError, match="duplicate"):
        edit_tool_record("T1 P7\nT2 P1 p2\n", 1, None)
