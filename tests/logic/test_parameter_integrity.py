"""Offline checks for conflicting parameter evidence."""
from unittest.mock import patch

import pytest

from machine.linuxcnc_files import IniFiles, parse_var_file
from machine.program_check import _write_var, check_program


@pytest.mark.parametrize("row", [
    "5241 9", "5241 1", "5241", "5241 garbage", "5241 3 extra", "5241 nan", "5241 1e999",
])
def test_unusable_parameter_cannot_replace_or_revive_valid_value(row):
    for lines in (["5241 1", row], [row, "5241 1"], [row, "5241 1", "5241 2"]):
        assert parse_var_file("\n".join(lines + ["5242 -2.5e-3"])) == {5242: -0.0025}


@pytest.mark.parametrize("row", [
    "5241 2", "5242", "5242 foo", "5242 1 extra", "5242 nan", "5242 -inf", "bad line",
])
def test_ambiguous_file_stops_before_interpreter(tmp_path, row):
    source = tmp_path / "sim.var"
    original = "5241 1\n" + row + "\n"
    source.write_text(original)
    ini = IniFiles(ini_path=str(tmp_path / "sim.ini"), linear_units="inch",
                   parameter_file=str(source))
    with patch("machine.program_check.subprocess.run", side_effect=AssertionError("invoked")) as run:
        result = check_program("M2\n", ini, rs274="fake", params={5241: 2.0})
    assert not result.passed
    assert "parameter" in result.error.lower() and "line 2" in result.error
    assert source.read_text() == original
    run.assert_not_called()


def test_clean_copy_with_override(tmp_path):
    source, dest = tmp_path / "sim.var", tmp_path / "copy.var"
    source.write_text("5221\t0.0\n\n5241 -2.5e-3\n5242 +1\n5243 0\n")
    _write_var(str(source), str(dest), {5221: 0.125})
    assert parse_var_file(dest.read_text(), strict=True) == {
        5221: 0.125, 5241: -0.0025, 5242: 1.0, 5243: 0.0}


def test_bad_override_never_reaches_interpreter(tmp_path):
    ini = IniFiles(ini_path=str(tmp_path / "sim.ini"), linear_units="inch")
    with patch("machine.program_check.subprocess.run", side_effect=AssertionError("invoked")):
        result = check_program("M2\n", ini, rs274="fake", params={5221: float("nan")})
    assert not result.passed and "nonfinite parameter override" in result.error
