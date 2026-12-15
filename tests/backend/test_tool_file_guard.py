"""Exercise the save boundary with a fake controller and disposable files."""
import os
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
    st.tool_table = [SimpleNamespace(id=1, zoffset=1.0, diameter=0.25)]
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert backend.poll().tools[0].comment == "original"
    backend._cmd.load_tool_table = lambda: calls.append("reload")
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
