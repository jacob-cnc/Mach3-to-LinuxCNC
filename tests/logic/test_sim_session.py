"""Offline session lifecycle checks. No LinuxCNC subprocess or HAL."""
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
from unittest.mock import Mock

import pytest

from tests.sim_session import headless, prepare_profile, record_profile

SOURCE = Path(__file__).resolve().parents[2] / "config" / "sim"


def test_isolation_and_explicit_restart(tmp_path):
    src = shutil.copytree(SOURCE, tmp_path / "src", ignore=shutil.ignore_patterns("sim.var*"))
    (src / "sim.var").write_bytes(b"old checkout state")
    (src / "sim.var.bak").write_bytes(b"backup")
    initial = prepare_profile(src, tmp_path / "first")
    expected = {p.relative_to(src) for p in src.rglob("*") if p.is_file()
                and p.suffix in (".ini", ".hal", ".tbl", ".ngc", ".sh")}
    assert {p.relative_to(initial.parent) for p in initial.parent.rglob("*") if p.is_file()} == expected
    for name in expected:
        assert (initial.parent / name).read_bytes() == (src / name).read_bytes()
    table = initial.parent / "tool.tbl"
    table.write_bytes(b"modified")
    assert (src / "tool.tbl").read_bytes() == (SOURCE / "tool.tbl").read_bytes()
    prior = initial.parent / "sim.var"
    prior.write_bytes(b"first run\r\n")
    restart = prepare_profile(src, tmp_path / "second", str(prior))
    new = restart.parent / "sim.var"
    assert new.read_bytes() == prior.read_bytes()
    new.write_bytes(b"changed")
    assert prior.read_bytes() == b"first run\r\n"
    assert (src / "sim.var").read_bytes() == b"old checkout state"
    assert (restart.parent / "tool.tbl").read_bytes() == (src / "tool.tbl").read_bytes()


@pytest.mark.parametrize("seed", ["sim.var", "absent", "blank", "tool.tbl"])
def test_bad_seed_is_never_silently_cold(tmp_path, seed):
    prior = tmp_path / "sim.var"
    if seed == "blank":
        prior.touch()
    value = {"sim.var": "sim.var", "tool.tbl": str(SOURCE / "tool.tbl")}.get(seed, str(prior))
    with pytest.raises(ValueError):
        prepare_profile(SOURCE, tmp_path / "run", value)


@pytest.mark.parametrize("mode", ["normal", "startup-error", "timeout", "early-exit"])
def test_shutdown_and_evidence(monkeypatch, tmp_path, mode):
    run = tmp_path / "run"
    ini = prepare_profile(SOURCE, run)
    proc = Mock()
    proc.poll.return_value = 1 if mode == "early-exit" else None
    if mode == "timeout":
        proc.wait.side_effect = [subprocess.TimeoutExpired("linuxcnc", 30), 0]
    launch = Mock(return_value=proc)
    monkeypatch.setattr(subprocess, "Popen", launch)
    def session():
        with headless(ini):
            if mode == "startup-error":
                raise RuntimeError("startup failed")
            record_profile(ini, "before-check")
            (ini.parent / "sim.var").write_bytes(b"persisted")
    if mode == "startup-error":
        with pytest.raises(RuntimeError, match="startup failed"):
            session()
    else:
        session()
    assert launch.call_args.args[0] == ["linuxcnc", str(ini)]
    assert launch.call_args.kwargs["cwd"] == str(ini.parent)
    assert launch.call_args.kwargs["env"]["MILL_HEADLESS_STOP"] == str(run / "stop")
    assert launch.call_args.kwargs["stdout"].closed
    assert (run / "stop").exists() == (mode != "early-exit")
    assert proc.terminate.called == (mode == "timeout")
    assert proc.wait.call_count == {"early-exit": 0, "timeout": 2}.get(mode, 1)
    log = (run / "profile.log").read_text()
    assert "startup sim.var absent" in log
    if mode != "startup-error":
        assert "before-check sim.var absent" in log
        assert "shutdown sim.var " + sha256(b"persisted").hexdigest() in log


@pytest.mark.parametrize("key", ["tool.tbl", "sim.var", "duplicate"])
def test_external_state_path_refused(tmp_path, key):
    src = shutil.copytree(SOURCE, tmp_path / "src", ignore=shutil.ignore_patterns("sim.var*"))
    ini = src / "industry-mill-sim.ini"
    text = ini.read_text(encoding="utf8")
    if key == "duplicate":
        text = text.replace("[EMCIO]", "[EMCIO]\nTOOL_TABLE = ../tool.tbl")
    else:
        text = text.replace(key, "../" + key)
    ini.write_text(text, encoding="utf8")
    with pytest.raises(ValueError, match="Unexpected SIM profile"):
        prepare_profile(src, tmp_path / "run")


def test_fixture_waits_for_private_ini(monkeypatch, tmp_path):
    import os
    import runpy
    import sys
    import tempfile
    import time
    from types import SimpleNamespace

    run = tmp_path / "trial"
    run.mkdir()
    ini = run / "config" / "sim" / "industry-mill-sim.ini"
    stat = Mock(side_effect=[Mock(ini_filename=str(SOURCE / ini.name)),
                             Mock(ini_filename=str(ini))])
    monkeypatch.setitem(sys.modules, "linuxcnc", SimpleNamespace(stat=stat, error=RuntimeError))
    monkeypatch.setitem(sys.modules, "hal", SimpleNamespace())
    monkeypatch.setattr(os, "geteuid", lambda: 1000, raising=False)
    monkeypatch.setattr(shutil, "which", lambda name: name)
    monkeypatch.setattr(tempfile, "mkdtemp", lambda **kw: str(run))
    monkeypatch.delenv("MILL_SIM_RESTART_VAR", raising=False)
    monkeypatch.setattr(subprocess, "run", Mock(return_value=Mock(stdout="mill-start-request")))
    monkeypatch.setattr(subprocess, "Popen", Mock(return_value=Mock(poll=lambda: None)))
    monkeypatch.setattr(time, "sleep", Mock())
    module = runpy.run_path(str(Path(__file__).parents[1] / "sim" / "test_sim_integration.py"))
    fixture = module["sim"].__wrapped__()
    try:
        assert next(fixture) == ini
        assert stat.call_count == 2
    finally:
        fixture.close()
    assert (run / "stop").exists()
