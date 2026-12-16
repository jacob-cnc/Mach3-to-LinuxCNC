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

TOOLS = (ToolEntry(4, 12.3456 / 25.4, 0.25, "metric entry"),
         ToolEntry(5, -1.23456789012345, 0.0625, "negative"))
OFFSET = (1.5, -0.25, 0.125)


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
        original = ToolEntry(1, 1.0, 0.25, "sim end mill placeholder")
        assert original in s.tools
        if phase == "write":
            assert len(s.tools) == 1 and s.offsets.wcs[1][:3] == (0., 0., 0.)
            ensure_on_and_homed(b)
            poll_for(b, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
            for entry in TOOLS:
                ok(b.set_tool(entry))
                poll_for(b, 5, lambda s: entry in s.tools)
            ok(b.set_work_offset("G55", dict(enumerate(OFFSET))))
            s = poll_for(b, 5, lambda s: s.offsets.wcs[1][:3] == OFFSET)
        assert sorted(s.tools, key=lambda t: t.number) == [original, *TOOLS], s.tools
        assert s.offsets.wcs[1][:3] == OFFSET
        assert s.active_wcs == "G54" and not s.offsets.wcs_live[1]
        if phase == "write":
            ok(b.machine_off())
            assert poll_for(b, 5, lambda s: s.power is not PowerState.ON).power is not PowerState.ON
        else:
            assert not b.command_log
    finally:
        b.close()


@pytest.mark.skipif(os.getenv("MILL_SIM_RESTART") != "1", reason="opt-in isolated restart")
def test_cold_tool_offset_restart():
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
