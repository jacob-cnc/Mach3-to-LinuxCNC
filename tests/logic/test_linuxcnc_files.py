"""LinuxCNC tool table and parameter file formats (no LinuxCNC needed)."""

import os

from machine.interface import ToolEntry
from machine.linuxcnc_files import (
    format_tool_table, parse_tool_table, parse_var_file, read_ini, wcs_from_params,
    wcs_params, write_atomically,
)


def test_wcs_parameter_numbers_follow_linuxcnc():
    assert wcs_params(0) == (5221, 5222, 5223)          # G54
    assert wcs_params(1) == (5241, 5242, 5243)          # G55
    assert wcs_params(8) == (5381, 5382, 5383)          # G59.3


def test_tool_table_round_trip_keeps_pocket_extra_words_and_comment():
    text = "T1 P1 D0.250 Z+1.000000 ;sim end mill placeholder\n" \
           "; a comment-only line\n" \
           "T5 P12 X0.1 D0.125 Z-0.5\n"
    lines = parse_tool_table(text)
    assert set(lines) == {1, 5}
    assert lines[1].comment == "sim end mill placeholder"
    assert lines[5].pocket == 12 and lines[5].extra == ("X0.1",)
    out = format_tool_table([ToolEntry(5, -0.75, 0.125, "edited"),
                             ToolEntry(2, 1.25, 0.0625, "")], lines)
    again = parse_tool_table(out)
    assert set(again) == {2, 5}                          # T1 dropped: not in entries
    assert again[5].pocket == 12 and again[5].extra == ("X0.1",)
    assert again[5].z_in == -0.75 and again[5].comment == "edited"
    assert again[2].pocket == 2 and again[2].diameter_in == 0.0625


def test_malformed_tool_lines_are_skipped():
    assert parse_tool_table("Tx P1\nT3 Zabc\nT4\n") == {4: parse_tool_table("T4")[4]}


def test_var_file_to_offsets():
    params = parse_var_file("5221\t1.5\n5222\t-2\n5241\t0.25\nbad line\n5220 1\n")
    rows = wcs_from_params(params)
    assert rows[0] == (1.5, -2.0, 0.0)
    assert rows[1] == (0.25, 0.0, 0.0)
    assert len(rows) == 9


def test_read_ini_makes_paths_absolute(tmp_path):
    ini = tmp_path / "m.ini"
    ini.write_text("[MILL_GUI]\nPROFILE = sim\n[EMCIO]\nTOOL_TABLE = tool.tbl\n"
                   "[RS274NGC]\nPARAMETER_FILE = sim.var\n[TRAJ]\nLINEAR_UNITS = inch\n")
    f = read_ini(str(ini))
    assert f.profile == "sim" and f.linear_units == "inch"
    assert f.tool_table == str(tmp_path / "tool.tbl")
    assert f.parameter_file == str(tmp_path / "sim.var")


def test_atomic_write_replaces_content(tmp_path):
    p = tmp_path / "tool.tbl"
    p.write_text("old\n")
    p.chmod(0o664)
    write_atomically(str(p), "new\n")
    assert p.read_text() == "new\n"
    if os.name == "posix":                      # Windows has no POSIX permission bits
        assert p.stat().st_mode & 0o777 == 0o664
    assert [x.name for x in tmp_path.iterdir()] == ["tool.tbl"]
