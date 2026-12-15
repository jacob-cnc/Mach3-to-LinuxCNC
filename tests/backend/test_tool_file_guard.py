"""Exercise the save boundary with a fake controller and disposable files."""
import os
from dataclasses import replace
from types import SimpleNamespace

import pytest

from machine.interface import OperatingMode, ToolEntry
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc


@pytest.fixture
def table(tmp_path):
    path = tmp_path / "tool.tbl"
    path.write_text("T1 P9 X0.02 D0.25 Z1 ;original\n")
    ini = tmp_path / "test.ini"
    ini.write_text("[MILL_GUI]\nPROFILE=sim\n[TRAJ]\nLINEAR_UNITS=inch\n"
                   "[EMCIO]\nTOOL_TABLE=tool.tbl\n")
    mod, st, calls = fake_linuxcnc(str(ini))
    mod.RCS_DONE = 1
    mod.RCS_ERROR = 3
    st.tool_table = [SimpleNamespace(id=1, zoffset=1.0, diameter=0.25)]
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert backend.poll().tools[0].comment == "original"
    backend._cmd.load_tool_table = lambda: calls.append("reload")
    backend._cmd.wait_complete = lambda timeout: mod.RCS_DONE
    calls.clear()
    return backend, path, calls


@pytest.mark.parametrize("change", ["missing", "same_time", "malformed", "duplicate"])
def test_refuse_overwrite(table, change):
    backend, path, calls = table
    stamp = path.stat().st_mtime_ns
    if change == "missing":
        path.unlink()
    else:
        raw = path.read_bytes()
        if change == "same_time":
            path.write_bytes(raw.replace(b"P9", b"P8"))
        elif change == "malformed":
            path.write_bytes(raw + b"T2 Zinvalid\n")
        else:
            path.write_bytes(raw + raw)
        os.utime(path, ns=(stamp, stamp))
    before = path.read_bytes() if path.exists() else None
    result = backend.set_tool(ToolEntry(1, 2, 0.25, "edited"))
    assert not result.ok and "table" in result.reason.lower()
    assert (path.read_bytes() if path.exists() else None) == before
    assert not calls


def test_save_invalidates_cache_and_requests_one_reload(table):
    backend, path, calls = table
    assert backend.set_tool(ToolEntry(1, 2, 0.25, "edited")).ok
    assert calls == ["reload"]
    assert "P9 X0.02" in path.read_text()
    assert backend.poll().tools[0].comment == "edited"


def test_refuse_controller_disagreement_after_refresh(table):
    backend, path, calls = table
    path.write_text("T1 P9 D0.25 Z3 ;external\n")
    backend._file_cache.clear()
    assert backend.poll().tools[0].comment == "external"
    before = path.read_bytes()
    result = backend.set_tool(ToolEntry(1, 2, 0.25, "edited"))
    assert not result.ok and "disagree" in result.reason
    assert path.read_bytes() == before
    assert not calls


@pytest.mark.parametrize("response", [-1, 3, 99, "disconnect"])
def test_reload_failure_identifies_saved_file(table, response):
    from machine.interface import CommandStatus

    backend, path, calls = table

    def wait(timeout):
        if response == "disconnect":
            raise RuntimeError("link lost")
        return response

    backend._cmd.wait_complete = wait
    result = backend.set_tool(ToolEntry(1, 2, 0.25, "edited"))
    assert calls == ["reload"]
    assert "edited" in path.read_text()
    expected = CommandStatus.TIMED_OUT if response == -1 else CommandStatus.REJECTED
    assert result.status == expected
    assert "saved" in result.reason and "reload" in result.reason


def test_disk_error_does_not_request_reload(table, monkeypatch):
    backend, path, calls = table
    before = path.read_bytes()

    def locked(*args):
        raise PermissionError("locked")

    monkeypatch.setattr("machine.live_backend.write_atomically", locked)
    result = backend.set_tool(ToolEntry(1, 2, 0.25, "edited"))
    assert not result.ok and "not saved" in result.reason
    assert path.read_bytes() == before
    assert not calls


@pytest.mark.parametrize("state", [{"tool_change_request": 1}, {"probe_busy": True}])
def test_setup_locks_tool_file(table, state):
    backend, path, calls = table
    original = path.read_bytes()
    idle = backend.snapshot
    backend._snap = replace(idle, **state)
    assert not backend.set_tool(ToolEntry(1, 2, 0.25)).ok
    assert not backend.delete_tool(1).ok
    assert path.read_bytes() == original
    assert not calls
    backend._snap = idle
    assert backend.set_tool(ToolEntry(1, 2, 0.25)).ok
    assert calls == ["reload"]


@pytest.mark.parametrize("field", ["T2", "P5", "z-4", "d0.125", "x0.005"])
def test_duplicate_word_is_not_silently_collapsed(table, field):
    backend, path, calls = table
    path.write_text(field + " " + path.read_text())
    backend._file_cache.clear()
    backend.poll()
    before = path.read_bytes()
    result = backend.set_tool(ToolEntry(1, 2, 0.25, "edited"))
    assert not result.ok and "duplicate" in result.reason
    assert path.read_bytes() == before and not calls


def test_add_and_delete_preserve_unrelated_lines(table):
    backend, path, calls = table
    original = "; setup notes\n\n" + path.read_text() + "; keep P9 with T1\n"
    path.write_text(original)
    assert backend.set_tool(ToolEntry(2, 2, 0.125, "added")).ok
    assert path.read_text().startswith(original)
    backend._stat.tool_table.append(SimpleNamespace(id=2, zoffset=2.0, diameter=0.125))
    backend.poll()
    assert backend.delete_tool(2).ok
    assert path.read_text() == original
    assert calls == ["reload", "reload"]
