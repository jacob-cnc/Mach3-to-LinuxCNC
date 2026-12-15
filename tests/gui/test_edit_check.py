"""Edit tab: 'Check' runs the program through LinuxCNC's interpreter."""

from machine.linuxcnc_files import IniFiles
from machine.program_check import Extents, ProgramCheck
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401

INI = IniFiles(ini_path="/sim/industry-mill-sim.ini", linear_units="inch")


def attach(win, checker):
    win.backend.controller_files = lambda: INI
    calls = []

    def fake(text, ini, tool, tlo, params=None):
        calls.append((text, ini, tool, tlo, params))
        return checker(text)
    win.edit.checker = fake
    return calls


def test_offline_mock_cannot_check(win, clock):
    step(win, clock, 0.05)
    ed = win.edit
    assert not ed.buttons["check"].isEnabled()
    assert "needs LinuxCNC" in ed.chip_check.text()
    assert ed.check_now() is None


def test_error_jumps_to_its_line(win, clock):
    calls = attach(win, lambda text: ProgramCheck(True, ok=False, error="bad word",
                                                  error_line=3))
    make_ready(win, clock)
    ed = win.edit
    ed.set_text("G20\nG0 X1\nG1 X3 Y-\nM2\n")
    step(win, clock, 0.05)
    assert ed.buttons["check"].isEnabled() and ed.chip_check.text() == "Not checked"
    res = ed.check_now()
    assert not res.passed
    assert ed.chip_check.text() == "Interpreter error, line 3: bad word"
    assert ed.editor.textCursor().blockNumber() == 2
    text, ini, tool, tlo, params = calls[0]
    assert ini is INI and tool == 0 and tlo is False
    assert params[5220] == 1.0                   # live offsets go with the check


def test_pass_then_edit_marks_it_stale(win, clock):
    ok = ProgramCheck(True, ok=True, moves=4, extents=Extents())
    attach(win, lambda text: ok)
    make_ready(win, clock)
    ed = win.edit
    ed.set_text("G20\nG0 X1\nM2\n")
    ed.check_now()
    assert ed.check_current()
    assert "all inside the soft limits" in ed.chip_check.text()
    ed.editor.appendPlainText("G0 X2")
    step(win, clock, 0.05)
    assert not ed.check_current()
    assert ed.chip_check.text() == "Edited since the last check"


def test_limit_problem_selects_the_line(win, clock):
    res = ProgramCheck(True, ok=True, moves=2,
                       limit_problems=[("Z", 2, "Z reaches 0.5000 in, above 0.0000")])
    attach(win, lambda text: res)
    make_ready(win, clock)
    ed = win.edit
    ed.set_text("G20\nG0 Z5\nM2\n")
    ed.check_now()
    assert ed.chip_check.text().startswith("Beyond travel: Z reaches 0.5000 in")
    assert ed.editor.textCursor().blockNumber() == 1


def test_background_check_does_not_block_the_gui(win, clock, qtbot):
    import threading
    gate = threading.Event()

    def slow(text):
        gate.wait(5)
        return ProgramCheck(True, ok=True, moves=1)
    attach(win, slow)
    make_ready(win, clock)
    ed = win.edit
    ed.set_text("G20\nG0 X1\nM2\n")
    ed.start_check()
    assert not ed.buttons["check"].isEnabled()
    assert "Checking" in ed.chip_check.text()
    step(win, clock, 0.1)                       # GUI keeps ticking meanwhile
    gate.set()
    qtbot.waitUntil(lambda: ed.last_check is not None, timeout=3000)
    assert ed.buttons["check"].isEnabled() and ed.check_current()


def test_crlf_and_latin1_files_load_exactly_as_saved_on_disk(win, clock, tmp_path):
    """Windows: text-mode saves write CRLF; the bytes on disk must still match."""
    from gui.edit.edit_tab import decode_text
    assert decode_text(b"G20\r\nG0 X1\r\n") == "G20\nG0 X1\n"
    assert decode_text("(café)\n".encode("latin-1")) == "(café)\n"
    make_ready(win, clock)
    p = tmp_path / "crlf.ngc"
    data = b"G20 G17 G90 G94\r\nG54\r\nG0 X1 Y1\r\nM2\r\n"
    p.write_bytes(data)
    assert win.edit.open_file(str(p))
    assert win.edit.load_to_controller().ok
    with open(win.gate.loaded.path, "rb") as f:
        assert f.read() == data                    # the exact bytes are what loads
