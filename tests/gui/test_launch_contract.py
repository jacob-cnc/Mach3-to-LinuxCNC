"""Argument parsing only. No QApplication, backend or machine attachment."""
import pytest

from gui.app import parse_args


@pytest.mark.parametrize("argv", [
    ["--mode", "offline", "--mode=sim"],
    ["--mode", "offline", "--mode", "live", "--confirm-live"],
    ["--mode=sim", "--mode=offline"],
    ["--mode", "live", "--confirm"],
    ["--mo", "offline"],
    ["--mode=offline", "--confirm-live"],
    ["--choose-mode", "--confirm-live"],
])
def test_ambiguous_launch_rejected(argv):
    with pytest.raises(SystemExit) as error:
        parse_args(argv)
    assert error.value.code == 2


@pytest.mark.parametrize("mode", ["offline", "sim", "live"])
def test_explicit_mode_preserved(mode):
    argv = ["--mode", mode]
    if mode == "live":
        argv.append("--confirm-live")
    args = parse_args(argv)
    assert args.mode == mode
    assert args.confirm_live == (mode == "live")



@pytest.mark.parametrize("argv", [["--mode", "live"], ["--mode=live"]])
@pytest.mark.parametrize("frozen", [True, False])
def test_desktop_rejects_live_before_backend(monkeypatch, argv, frozen):
    monkeypatch.setattr("sys.frozen", frozen, raising=False)
    monkeypatch.setattr("sys.stderr", None)
    with pytest.raises(SystemExit) as error:
        parse_args(argv + ["--confirm-live"], desktop=not frozen)
    assert error.value.code == 2


def test_desktop_retains_offline_and_picker(monkeypatch):
    monkeypatch.setattr("sys.frozen", True, raising=False)
    assert parse_args(["--mode=offline"]).mode == "offline"
    assert parse_args(["--choose-mode"]).choose_mode
