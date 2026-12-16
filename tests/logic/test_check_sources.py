"""Exercise temporary interpreter copies with no controller or interpreter."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from machine.linuxcnc_files import IniFiles
from machine.program_check import check_program
from tests.logic.test_canon_evidence import HEAD, LIMITS, MOVE


@pytest.fixture
def files(tmp_path):
    return IniFiles(ini_path=str(tmp_path / "sim.ini"), linear_units="inch",
                    tool_table=str(tmp_path / "tool.tbl"),
                    parameter_file=str(tmp_path / "sim.var"), limits=LIMITS)


@pytest.mark.parametrize("kind", ["absent", "directory"])
def test_configured_table_required(files, kind):
    if kind == "directory":
        Path(files.tool_table).mkdir()
    with patch("machine.program_check.subprocess.run", side_effect=AssertionError("invoked")):
        result = check_program("M2\n", files, rs274="fake")
    assert not result.passed and "tool table" in result.summary().lower()


@pytest.mark.parametrize("change", ["tool", "parameter", "new", "lost", "none", "fresh"])
def test_recheck_sources_after_interpreter(files, change):
    table, var = Path(files.tool_table), Path(files.parameter_file)
    table.write_text("T1 P1 Z1\n")
    if change not in ("new", "fresh"):
        var.write_text("5221 1\n")

    def invoke(args, **kwargs):
        copied = Path(args[args.index("-t") + 1])
        params = Path(args[args.index("-v") + 1])
        assert copied != table and copied.read_bytes() == table.read_bytes()
        assert params != var
        params.write_text("5221 123\n")
        if change == "tool":
            table.write_text("T1 P1 Z2\n")
        elif change in ("parameter", "new"):
            var.write_text("5221 100\n")
        elif change == "lost":
            var.unlink()
        return SimpleNamespace(stdout=HEAD + MOVE, stderr="", returncode=0)

    with patch("machine.program_check.subprocess.run", invoke):
        result = check_program("G20\nG0 X1 Y1 Z-1\nM2\n", files, rs274="fake")
    if change in ("none", "fresh"):
        assert result.passed, result.summary()
        assert (not var.exists() if change == "fresh" else var.read_text() == "5221 1\n")
    else:
        assert not result.passed and "changed" in result.summary().lower()
