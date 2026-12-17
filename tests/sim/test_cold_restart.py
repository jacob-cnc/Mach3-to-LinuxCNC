"""Opt-in controller restart. Run only via the isolated SIM test runner."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import pytest

from tests.sim.test_sim_integration import (
    INI, LiveBackend, OperatingMode, PowerState, ensure_on_and_homed, gets,
    halcmd, headless, linuxcnc, ok, poll_for, prepare_profile,
)
from machine.interface import ToolEntry
from machine.tool_shape import parse_comment

# Comments carry the Tools editor's field tag (1633f1f): a flat end mill with
# a free-text note, so the editor and backend paths write identical lines.
TOOLS = (ToolEntry(4, 12.3456 / 25.4, 0.25, "[FLAT] metric entry"),
         ToolEntry(5, -1.23456789012345, 0.0625, "[FLAT] negative"))
OFFSET = (1.5, -0.25, 0.125)


def session(ini, phase, editor=False):
    assert phase in ("write", "read") and os.getenv("MILL_SIM_RESTART") == "1"
    assert ini.name == Path(INI).name and ini.read_bytes() == Path(INI).read_bytes()
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            if "mill-start-request" in halcmd("show", "sig", "mill-start-request"):
                st = linuxcnc.stat()
                st.poll()
                if st.ini_filename and os.path.samefile(st.ini_filename, ini):
                    break
        except (subprocess.CalledProcessError, linuxcnc.error, OSError):
            pass
        time.sleep(0.5)
    else:
        raise AssertionError("Expected SIM profile did not start")

    if editor:
        from PyQt5.QtWidgets import QApplication
        from gui.unit_state import UnitState
        from gui.tools.tools_tab import ToolsTab
        from gui.offsets.offsets_tab import OffsetsTab

        app = QApplication([])
    b = LiveBackend(OperatingMode.SIM)
    try:
        assert not b.connect_error and b.mode is OperatingMode.SIM
        s = poll_for(b, 5, lambda s: s.connected and len(s.axes) == 3 and s.tools)
        print(phase, "backend", os.getpid(), s.power, s.active_wcs, s.tools, s.offsets.wcs[1])
        assert s.power is not PowerState.ON and not s.all_homed
        original = ToolEntry(1, 1.0, 0.25, "sim end mill placeholder")
        assert original in s.tools
        if editor:
            units = UnitState()
            tools = ToolsTab(b, units)
            offsets = OffsetsTab(b, units)
            tools.update_snapshot(s)
            offsets.update_snapshot(s)
            offsets.select(1)
        if phase == "write":
            assert len(s.tools) == 1 and s.offsets.wcs[1][:3] == (0., 0., 0.)
            ensure_on_and_homed(b)
            s = poll_for(b, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
            for entry in TOOLS:
                if editor:
                    tools.update_snapshot(s)
                    tools.spin_number.setValue(entry.number)
                    tools.entry_z.set_value_in(entry.z_offset_in)
                    tools.entry_dia.set_value_in(entry.diameter_in)
                    tools.edit_comment.setText(parse_comment(entry.comment)[1])
                    assert tools.editor_entry() == entry
                    b.poll()
                    ok(tools.save_tool())
                else:
                    ok(b.set_tool(entry))
                s = poll_for(b, 10, lambda s: entry in s.tools)
            if editor:
                offsets.update_snapshot(s)
                for i, value in enumerate(OFFSET):
                    offsets.entries[i].set_value_in(value)
                b.poll()
                ok(offsets.set_all())
            else:
                ok(b.set_work_offset("G55", dict(enumerate(OFFSET))))
            s = poll_for(b, 5, lambda s: s.offsets.wcs[1][:3] == OFFSET)
        assert sorted(s.tools, key=lambda t: t.number) == [original, *TOOLS], s.tools
        assert s.offsets.wcs[1][:3] == OFFSET
        assert s.active_wcs == "G54" and not s.offsets.wcs_live[1]
        if phase == "write":
            ok(b.machine_off())
            assert poll_for(b, 5, lambda s: s.power is not PowerState.ON).power is not PowerState.ON
        else:
            if editor:
                for metric in (False, True):
                    assert units.is_metric == metric
                    app.processEvents()
                    rows = {tools.table.item(r, 0).text():
                            tuple(tools.table.item(r, c).text() for c in (1, 2, 4))
                            for r in range(tools.table.rowCount())}
                    for t in TOOLS:
                        tools.spin_number.setValue(t.number)
                        assert tools.editor_entry() == t
                        assert rows[f"T{t.number}"] == (
                            units.length(t.diameter_in, sign=False),
                            units.length(t.z_offset_in), parse_comment(t.comment)[1])
                    assert tuple(offsets.entries[i].value_in() for i in range(3)) == OFFSET
                    print("cold editor", units.suffix, rows, "G55", OFFSET)
                    units.toggle()
            assert not b.command_log
    finally:
        b.close()


@pytest.mark.skipif(os.getenv("MILL_SIM_RESTART") != "1", reason="opt-in isolated restart")
@pytest.mark.parametrize("path", ["backend", "editor"])
def test_cold_tool_offset_restart(path):
    root = Path(tempfile.mkdtemp(prefix="mill-restart-")).resolve()
    ini = prepare_profile(Path(INI).parent, root)
    saved = None
    for phase in ("write", "read"):
        with headless(ini) as proc:
            print(phase, "controller launcher", proc.pid)
            child = ("from tests.sim.test_cold_restart import session, Path, sys; "
                     "session(Path(sys.argv[1]), sys.argv[2], sys.argv[3] == 'editor')")
            subprocess.run([sys.executable, "-B", "-c", child,
                            str(ini), phase, path], check=True, timeout=240)
            assert proc.poll() is None
        assert proc.returncode == 0
        digests = {name: sha256((ini.parent / name).read_bytes()).hexdigest()
                   for name in ("tool.tbl", "sim.var")}
        if saved is None:
            saved = digests
        else:
            assert digests == saved
        (root / "stop").rename(root / ("stop-" + phase))
        (root / "linuxcnc.log").rename(root / (phase + ".log"))
    print((root / "profile.log").read_text())
