"""P4.7 disk inputs used by the standalone interpreter."""
import os
from pathlib import Path

import pytest

from tests.gui.test_snapshot_bytes import gate, staged, INI  # noqa: F401


@pytest.fixture
def sources(staged, monkeypatch):
    for key, value in (("ini_path", "[TRAJ]\nLINEAR_UNITS=inch\n"),
                       ("tool_table", "T1 P1 Z1 D0.25\n"),
                       ("parameter_file", "5220 1\n5221 0.001\n")):
        path = staged / key
        path.write_bytes(value.encode())
        monkeypatch.setattr(INI, key, str(path), raising=False)
    return INI


@pytest.mark.parametrize("name", ["ini_path", "tool_table", "parameter_file"])
@pytest.mark.parametrize("when", ["pending", "approved", "missing"])
def test_interpreter_files_must_stay_current(gate, mock, sources, name, when):
    path = Path(getattr(sources, name))
    before = path.read_bytes()
    if when == "missing":
        path.unlink()
        assert gate.begin_check(mock.snapshot)
        assert not gate.checker.calls
        return
    assert not gate.begin_check(mock.snapshot)
    gate._pending[2].result(5)
    if when == "approved":
        gate.poll(mock.snapshot)
        assert gate.passed and not gate.start_block_reason(mock.snapshot)
    stamp = path.stat().st_mtime_ns
    path.write_bytes(before[:-2] + b"9\n")
    os.utime(path, ns=(stamp, stamp))
    if when == "pending":
        gate.poll(mock.snapshot)
    assert gate.start_block_reason(mock.snapshot)
    assert not gate.passed
    path.write_bytes(before)
    assert gate.start_block_reason(mock.snapshot)
