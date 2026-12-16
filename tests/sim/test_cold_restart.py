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

def session(ini, phase):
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

    b = LiveBackend(OperatingMode.SIM)
    try:
        assert not b.connect_error and b.mode is OperatingMode.SIM
        s = poll_for(b, 5, lambda s: s.connected and len(s.axes) == 3 and s.tools)
        print(phase, "backend", os.getpid(), s.power, s.active_wcs, s.tools, s.offsets.wcs[1])
        assert s.power is not PowerState.ON and not s.all_homed
        from tests.sim.test_sim_integration import mdi_wait, _gate_settle
        from gui.program_gate import ProgramGate
        from gui.run.run_tab import RunTab
        from gui.unit_state import UnitState
        from PyQt5.QtWidgets import QApplication
        from unittest.mock import patch
        app = QApplication.instance() or QApplication([])
        name = "plate-mm-v2-G21.txt"
        expected = "02a2c175ec224e5e0dd036e9e092e09a05d4da35549c46d5968c96300542876e"
        data = (Path(os.environ["MILL_SIM_CAM_DIR"]) / name).read_bytes()
        assert sha256(data).hexdigest() == expected
        assert not s.program_file and not s.pending_start_request
        ensure_on_and_homed(b)
        poll_for(b, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
        mdi_wait(b, "G20 G90 G49 G54")
        offset = (3., 3., -2.)
        tools = [ToolEntry(i, 1.0, diameter, "SIM plate")
                 for i, diameter in ((1, 0.125), (2, 0.25))]
        if phase == "write":
            mdi_wait(b, "G10 L2 P1 X3 Y3 Z-2")
            for entry in tools:
                ok(b.set_tool(entry))
                poll_for(b, 5, lambda s: entry in s.tools)
        s = b.poll()
        print(phase, "setup", s.offsets.wcs[0][:3], s.tools, flush=True)
        assert s.offsets.wcs[0][:3] == pytest.approx(offset, abs=1e-9, rel=0)
        assert all(t in s.tools for t in tools), s.tools
        gate = ProgramGate(b)
        gate.poll(b.poll())
        ok(gate.load(data, Path(name).with_suffix(".ngc").name))
        s = poll_for(b, 5, lambda s: s.program_file == gate.loaded.path)
        gate.poll(s)
        assert gate.loaded.digest == expected and Path(s.program_file).read_bytes() == data
        assert "press Check" in gate.start_block_reason(s)
        assert gate.begin_check(s) == ""
        s = _gate_settle(gate, b, seconds=60)
        assert gate.start_block_reason(s) == "", gate.outcome.summary()
        assert s.program_file == gate.loaded.path and Path(s.program_file).read_bytes() == data
        tab = RunTab(b, UnitState(), gate)
        try:
            tab.update_snapshot(s)
            assert tab.btn_digest.isEnabled()
            with patch("gui.run.run_tab.QApplication") as application:
                tab.btn_digest.click()
                application.clipboard.return_value.setText.assert_called_once_with(expected)
            print(phase, "Run digest", expected, gate.outcome.summary(), offset)
        finally:
            tab.close_review()
            gate.close()
        b.poll()
        ok(b.machine_off())
        poll_for(b, 5, lambda s: s.power is not PowerState.ON)
    finally:
        b.close()


@pytest.mark.skipif(os.getenv("MILL_SIM_RESTART") != "1", reason="opt-in isolated restart")
def test_cold_cam_restart():
    root = Path(tempfile.mkdtemp(prefix="mill-restart-")).resolve()
    ini = prepare_profile(Path(INI).parent, root)
    saved = None
    for phase in ("write", "read"):
        with headless(ini) as proc:
            print(phase, "controller launcher", proc.pid)
            child = ("from tests.sim.test_cold_restart import session, Path, sys; "
                     "session(Path(sys.argv[1]), sys.argv[2])")
            subprocess.run([sys.executable, "-B", "-c", child,
                            str(ini), phase], check=True, timeout=240)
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
