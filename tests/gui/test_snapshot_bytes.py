"""Verify the staged bytes independently of file size, path and timestamp."""
import os
from pathlib import Path

import pytest

from gui.program_gate import ProgramGate
from machine.interface import OperatingMode
from tests.conftest import ready
from tests.gui.test_program_gate import INI, FakeChecker, staged  # noqa: F401
from tests.gui.test_run_resume import PROGRAM


@pytest.fixture
def gate(mock, clock, staged):
    ready(mock, clock)
    mock.mode = OperatingMode.SIM
    mock.controller_files = lambda: INI
    gate = ProgramGate(mock)
    gate.checker = FakeChecker()
    assert gate.load(PROGRAM.encode(), "source.ngc").ok
    gate.poll(mock.poll())
    return gate


def alter(gate):
    path = Path(gate.loaded.path)
    stamp = path.stat().st_mtime_ns
    path.chmod(0o644)
    path.write_bytes(PROGRAM.replace("X1.75", "X1.25").encode())
    os.utime(path, ns=(stamp, stamp))
    path.chmod(0o444)
    assert path.stat().st_size == len(PROGRAM.encode())


def test_mismatch_before_check(gate, mock):
    alter(gate)
    assert "snapshot" in gate.begin_check(mock.snapshot)
    assert not gate.checker.calls


def test_mismatch_before_delivery(gate, mock):
    assert not gate.begin_check(mock.snapshot)
    gate._pending[2].result(5)
    alter(gate)
    gate.poll(mock.poll())
    assert gate.passed is None
    assert "snapshot" in gate.start_block_reason(mock.snapshot)


@pytest.mark.parametrize("change", ["edit", "remove"])
def test_mismatch_at_start_revokes_pass(gate, mock, change):
    assert not gate.begin_check(mock.snapshot)
    gate._pending[2].result(5)
    gate.poll(mock.poll())
    assert gate.passed and not gate.start_block_reason(mock.snapshot)
    if change == "remove":
        path = Path(gate.loaded.path)
        path.chmod(0o644)
        path.unlink()
    else:
        alter(gate)
    assert "snapshot" in gate.start_block_reason(mock.snapshot)
    assert gate.passed is None
    path = Path(gate.loaded.path)
    if path.exists():
        path.chmod(0o644)
    path.write_bytes(PROGRAM.encode())
    assert gate.start_block_reason(mock.snapshot)
