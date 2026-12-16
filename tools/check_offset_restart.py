"""Replay a disposable parameter file across fresh Qt processes with fake status."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ACTIVE = (-1.25, .5, -.125)
SAVED = (.125, -2.5, .75)
CHANGED = (-.625, 1.5, -.25)
LAST = (3., -4., .5)


def session(gui, root, phase):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(gui))
    sys.modules["hal"] = sys.modules["linuxcnc"] = None
    from PyQt5.QtWidgets import QApplication
    from gui.offsets.offsets_tab import OffsetsTab
    from gui.unit_state import UnitState
    from machine.interface import OperatingMode
    from machine.live_backend import LiveBackend
    from tests.backend.test_live_backend import fake_linuxcnc

    app = QApplication([])
    mod, stat, calls = fake_linuxcnc(str(root / "mock.ini"))
    stat.g5x_index = 1
    stat.g5x_offset = ACTIVE + (0.,) * 6
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    units = UnitState()
    tab = OffsetsTab(backend, units)
    try:
        expected = {0: ACTIVE}
        if phase != "missing":
            expected[8] = LAST
        if phase in ("initial", "reopen", "changed"):
            expected[1] = CHANGED if phase == "changed" else SAVED
        for index, metric in enumerate((False, True, False, True)):
            if index:
                units.toggle()
            assert units.is_metric == metric
            snap = backend.poll()
            tab.update_snapshot(snap)
            assert snap.active_wcs == "G54"
            for row in range(9):
                assert snap.offsets.wcs_available[row] == (row in expected)
                assert snap.offsets.wcs_live[row] == (row == 0)
                cells = [tab.table.item(row, col).text() for col in (1, 2, 3)]
                if row not in expected:
                    assert cells == ["--"] * 3, (phase, row, cells)
                    tab.table.selectRow(row)
                    assert not any(button.isEnabled() for button in
                                   (*tab.set_buttons, tab.btn_set_all, tab.btn_activate))
                    continue
                source = "controller (live)" if row == 0 else "parameter file"
                assert tab.table.item(row, 5).text() == source
                assert snap.offsets.wcs[row] == expected[row]
                target = [f"{v*25.4:+.3f}" if metric else f"{v:+.4f}" for v in expected[row]]
                assert cells == target, (phase, row, cells, target)
        assert not calls and not backend.command_log
    finally:
        tab.close()
        backend.close()
        app.processEvents()
    assert not calls and not backend.command_log


def replay(gui):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "mock.ini").write_text("[MILL_GUI]\nPROFILE=sim\n[TRAJ]\nLINEAR_UNITS=inch\n"
                                       "[RS274NGC]\nPARAMETER_FILE=fixture.var\n")
        path = root / "fixture.var"
        first = b"5221 99\n5222 98\n5223 97\n5241 0.125\n5242 -2.5\n5243 0.75\n"
        last = b"5381 3\n5382 -4\n5383 0.5\n"
        for phase, data in (
            ("initial", first + last), ("reopen", first + last),
            ("incomplete", b"5241 1\n5242 2\n" + last),
            ("duplicate", first + b"5241 7\n" + last), ("missing", None),
            ("changed", b"5241 -0.625\n5242 1.5\n5243 -0.25\n" + last),
        ):
            if data is None:
                path.unlink()
            elif phase != "reopen":
                path.write_bytes(data)
            subprocess.run([sys.executable, "-B", __file__, str(gui), str(root), phase],
                           check=True, timeout=45)
            assert (path.read_bytes() if path.exists() else None) == data
            print(phase, "passed")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 4):
        sys.exit("Usage without -O: python tools/check_offset_restart.py TRUSTED_GUI_ROOT")
    source = Path(sys.argv[1]).resolve(strict=True)
    if len(sys.argv) == 2:
        replay(source)
    else:
        session(source, Path(sys.argv[2]), sys.argv[3])
