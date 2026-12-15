"""Standalone CAM report semantics without invoking a controller or interpreter."""
from dataclasses import replace
from hashlib import sha256
from unittest.mock import Mock

import pytest

from machine.program_check import ProgramCheck
from tools import check_cam_outputs as cam


@pytest.fixture
def trial(tmp_path, monkeypatch):
    sample = tmp_path / "plate.txt"
    sample.write_bytes(b"G20 G17 G90 G94\r\nG54\r\nG0 X1 Y1\r\nM2\r\n")
    result = ProgramCheck(True, ok=True, moves=1)
    result.extents.add((5, 5, 0), 3)
    check = Mock(return_value=result)
    monkeypatch.setattr(cam, "check_program", check)
    monkeypatch.setattr(cam, "find_rs274", lambda: "synthetic")
    return sample, check


def test_preserve_exact_input_identity(trial, capsys):
    path, check = trial
    assert cam.main([str(path)]) == 0
    assert sha256(path.read_bytes()).hexdigest() in capsys.readouterr().out
    assert check.call_args.args[0] == path.read_text()


def test_ignore_persistent_sim_state(trial, monkeypatch):
    path, check = trial
    var = path.with_suffix(".var")
    var.write_text("5210 1\n5211 2\n")
    read = cam.read_ini
    monkeypatch.setattr(cam, "read_ini", lambda p: replace(read(p), parameter_file=str(var)))
    assert cam.main([str(path)]) == 0
    assert not check.call_args.args[1].parameter_file
    assert check.call_args.kwargs["params"] == {5220: 1, 5221: 4, 5222: 4, 5223: -2}


@pytest.mark.parametrize("field", ["complete", "available", "ok", "moves"])
def test_incomplete_is_not_inside_travel(trial, capsys, field):
    path, check = trial
    setattr(check.return_value, field, 0)
    status = cam.main([str(path)])
    report = capsys.readouterr().out
    assert "inside travel" not in report
    assert "BLOCK" in report and status == 1


def test_travel_violation(trial):
    path, check = trial
    check.return_value.limit_problems.append(("X", 3, "outside"))
    assert cam.main([str(path)]) == 1


@pytest.mark.parametrize("bad", [b"G91\nM2\n", b"(bad byte \xff)\nM2\n", b"", b"M2\x00\n", None])
def test_failed_file_does_not_hide_other_results(trial, bad, capsys):
    path, check = trial
    other = path.with_name("bad.txt")
    if bad is not None:
        other.write_bytes(bad)
    status = cam.main([str(other), str(path)])
    out = capsys.readouterr().out
    assert "bad.txt: BLOCK" in out and "plate.txt: PASS" in out
    assert status == 1
    if bad != b"G91\nM2\n":
        assert check.call_count == 1


def test_missing_interpreter(trial, monkeypatch):
    path, check = trial
    monkeypatch.setattr(cam, "find_rs274", lambda: None)
    assert cam.main([str(path)]) == 2
    check.assert_not_called()

@pytest.mark.parametrize("value", [float("nan"), float("inf"), -2])
def test_invalid_xyz_is_unverified(trial, capsys, value):
    path, check = trial
    check.return_value.extents.hi[2] = value
    assert cam.main([str(path)]) == 1
    assert "unverified" in capsys.readouterr().out

@pytest.mark.parametrize("limits", [(), ((0, 1),) * 2, ((0, float("inf")),) * 3,
                                    ((0, float("nan")),) * 3, ((1, 1),) * 3, ((1, 0),) * 3])
def test_unusable_limits(trial, monkeypatch, limits, capsys):
    path, check = trial
    read = cam.read_ini
    monkeypatch.setattr(cam, "read_ini", lambda p: replace(read(p), limits=limits))
    assert cam.main([str(path)]) == 1
    assert "limits" in capsys.readouterr().out
    check.assert_not_called()
