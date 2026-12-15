"""P8.5 offline Qt to disk to fresh-process replay, with fake bindings only."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace


ORIGINAL = "T1 P8 X0.01 Z-1.23456789 D0.12345678 ;initial"
OTHER = "T7  P5  Z0.25 D0.125 ;other tool"
EXPECTED = "T1 P8 X0.01 D0.12345678 Z-1.23456789 ;revised"


def session(gui, root, phase):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(gui))
    sys.modules["hal"] = sys.modules["linuxcnc"] = None
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication
    from gui.tools.tools_tab import ToolsTab
    from gui.unit_state import UnitState
    from machine.interface import CommandStatus, OperatingMode, ToolEntry
    from machine.live_backend import LiveBackend
    from tests.backend.test_live_backend import fake_linuxcnc

    app = QApplication([])
    path = root / "tool.tbl"
    mod, stat, calls = fake_linuxcnc(str(root / "mock.ini"))
    mod.RCS_DONE = 1
    # Independent minimal reader for these fixtures. Reopen from disk in each
    # new process rather than sharing the GUI parser or controller objects.
    def readback():
        table = []
        for line in path.read_text().splitlines():
            words = line.partition(";")[0].split()
            if words:
                fields = {w[0]: w[1:] for w in words}
                table.append(SimpleNamespace(id=int(fields["T"]), zoffset=float(fields["Z"]),
                                             diameter=float(fields["D"])))
        stat.tool_table = table

    readback()
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    units = UnitState()
    tab = ToolsTab(backend, units)
    try:
        tab.update_snapshot(backend.poll())
        assert not calls and not backend.command_log
        if phase == "reopen":
            assert tab.editor_entry() == ToolEntry(1, -1.23456789, 0.12345678, "revised")
            assert not calls and not backend.command_log
            return

        def reload_table():
            calls.append("reload")
            if phase == "ack":
                readback()

        backend._cmd.load_tool_table = reload_table
        backend._cmd.wait_complete = lambda timeout: mod.RCS_DONE if phase == "ack" else -1
        assert tab.editor_entry().comment == "initial"
        QTest.keyClick(tab.entry_z.edit, Qt.Key_Return)
        units.toggle()
        QTest.keyClick(tab.entry_dia.edit, Qt.Key_Return)
        tab.edit_comment.setText("revised")
        result = tab.save_tool()
        assert calls == ["reload"]
        if phase == "ack":
            assert result.ok
        else:
            assert result.status == CommandStatus.TIMED_OUT
            assert "reload unconfirmed" in result.reason
        assert path.read_text().splitlines() == [";fixture", OTHER, EXPECTED]
    finally:
        tab.close()
        backend.close()
        app.processEvents()


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable restart assertions")
    if len(sys.argv) != 2:
        sys.exit("Usage: python tools/check_tool_restart.py TRUSTED_GUI_ROOT")
    gui = Path(sys.argv[1]).resolve(strict=True)
    for outcome in ("ack", "timeout"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tool.tbl").write_text(f";fixture\n{OTHER}\n{ORIGINAL}\n")
            (root / "mock.ini").write_text("[MILL_GUI]\nPROFILE=sim\n[TRAJ]\nLINEAR_UNITS=inch\n"
                                           "[EMCIO]\nTOOL_TABLE=tool.tbl\n")
            for phase in (outcome, "reopen"):
                subprocess.run([sys.executable, "-B", "-c",
                                "import sys; from pathlib import Path; "
                                "from check_tool_restart import session; "
                                "session(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])",
                                str(gui), str(root), phase], cwd=Path(__file__).resolve().parent,
                               check=True, timeout=45)
            print(f"{outcome}: exact tool dimensions and notes survived process restart")
