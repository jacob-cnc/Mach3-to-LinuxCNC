"""Operator walkthrough of the mill GUI against a running SIM, via widgets only.

Clicks Reset, Machine On, Home All, sends an MDI move, loads T1 through the
confirm handshake, touches off X/Y/Z, loads a program in Edit, runs Check on
the Run tab, presses the panel Cycle Start through HAL and waits for the end.
Saves a screenshot per step. Start SIM headless first (MILL_HEADLESS=1).

  Set MILL_SIM_SHIFT=1 for a pause, resume, endpoint and Machine Off check on the default demo.
  QT_QPA_PLATFORM=offscreen python tools/sim_walkthrough.py OUT_DIR [PROGRAM.ngc]
"""
import os, subprocess, sys, time
from hashlib import sha256
from pathlib import Path
from PyQt5.QtWidgets import QApplication
sys.path.insert(0, os.getcwd())
from gui.main_window import MainWindow, apply_theme, enable_lathe_dpi
from machine.factory import create_backend
from machine.cycle import ProgramState
from machine.interface import mdi_block_reason, touch_off_block_reason, tool_change_confirm_block_reason

shift = os.environ.get("MILL_SIM_SHIFT") == "1"
if shift and len(sys.argv) != 2:
    raise SystemExit("Shift checks require the built-in demo alone")
OUT = sys.argv[1]
DEMO = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.getcwd(), "examples", "demo_pocket_outline.ngc")
os.makedirs(OUT, exist_ok=True)
enable_lathe_dpi()
app = QApplication([]); apply_theme(app)
b = create_backend("sim")
win = MainWindow(b); win.resize(1920, 1080); win.show()
n = [0]

def wait(sec, until=None):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents(); time.sleep(0.02)
        if until and until(b.snapshot):
            return True
    return until(b.snapshot) if until else True

def shot(name, tab=None):
    if tab:
        for i in range(win.tabs.count()):
            if win.tabs.tabText(i) == tab: win.tabs.setCurrentIndex(i)
    wait(0.3); n[0] += 1
    win.grab().save(f"{OUT}/{n[0]:02d}-{name}.png")

def click(btn, what):
    wait(0.3)
    assert btn.isEnabled(), f"{what} is disabled: {btn.toolTip()!r}"
    btn.click(); print("CLICK", what)

def step(msg):
    s = b.snapshot
    print("STEP", msg, "| tool", s.tool, "tlo", round(s.offsets.tool_length_in, 4), "g54z", round(s.offsets.wcs[0][2], 4), "workz", round(s.axes[2].work_in, 4)); sys.stdout.flush()

def set_panel(sig, level):
    # Keep the GUI polling while halcmd starts, particularly on emulated hosts.
    with subprocess.Popen(["halcmd", "sets", sig, level]) as proc:
        if not wait(10, lambda _: proc.poll() is not None):
            proc.kill()
            raise TimeoutError(sig)
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, proc.args)


def press_panel(sig):
    try:
        set_panel(sig, "1")
        wait(0.2)
    finally:
        set_panel(sig, "0")
    wait(0.2)


step("start"); wait(2); shot("startup", "Manual")
step("reset + machine on")
click(win.ribbon.btn_reset, "Reset"); wait(1)
click(win.ribbon.btn_power, "Machine On")
assert wait(3, lambda s: s.power.value == "on"), b.snapshot.power
step("home all"); click(win.manual.btn_home, "Home All")
assert wait(60, lambda s: s.all_homed and s.at_rest), "homing"
shot("homed")
step("MDI to work datum")
win.manual.mdi_line.setText("G53 G0 X3 Y3 Z-1.2"); click(win.manual.btn_send, "MDI Send")
assert wait(30, lambda s: s.at_rest and abs(s.axes[2].machine_in + 1.2) < 1e-6), [a.machine_in for a in b.snapshot.axes]
hint = getattr(win.manual, "lbl_touch_hint", None)
if hint is not None:
    wait(0.5)
    print("HINT before tool", hint.isHidden(), repr(hint.text()))
    assert not hint.isHidden() and "no tool length" in hint.text(), "no Set Z hint with T0"
step("tool 1 in spindle")
if b.snapshot.tool != 1:
    assert wait(15, lambda s: not mdi_block_reason(s)), mdi_block_reason(b.snapshot)
    result = b.change_tool(1)
    assert result.ok, result.reason
    assert wait(15, lambda s: s.tool_change_request == 1), b.snapshot.messages
    shot("tool change prompt")
    # Rendering a screenshot can outlast the freshness window on a slow guest.
    before = b.snapshot.sequence
    assert wait(15, lambda s: s.sequence != before and
                not tool_change_confirm_block_reason(s, 1)), tool_change_confirm_block_reason(b.snapshot, 1)
    result = b.confirm_tool_change(1)
    assert result.ok, result.reason
    assert wait(15, lambda s: s.tool == 1 and not touch_off_block_reason(s)), b.snapshot.messages
if hint is not None:
    wait(0.5)
    assert hint.isHidden(), "Set Z hint still shown with T1 and its length active"
step("touch off X Y Z = 0")
for i in range(3):
    assert wait(15, lambda s: not touch_off_block_reason(s)), touch_off_block_reason(b.snapshot)
    win.manual.touch_entries[i].set_value_in(0.0)
    click(win.manual.touch_buttons[i], f"Set {'XYZ'[i]}")
    assert wait(3, lambda s, i=i: abs(s.axes[i].work_in) < 1e-6), i
shot("datum set")
step("open + load program in Edit")
assert win.edit.open_file(DEMO)
click(win.edit.buttons["load"], "Load to controller")
assert wait(5, lambda s: s.program_file != ""), "not loaded"
shot("loaded", "Edit")
step("Cycle Start before Check is refused")
req0 = b.snapshot.pending_start_request
press_panel("cycle-start")
wait(1.5)
assert b.snapshot.program_state is not ProgramState.RUNNING, "ran without Check"
print("REFUSED", repr(win.run.lbl_start_gate.text()))
assert win.run.lbl_start_gate.text().strip(), "no Start refusal shown on Run"
shot("start refused", "Run")
step("Check on Run tab"); shot("run before check", "Run")
click(win.run.btn_check, "Check")
wait(60, lambda s: "Check passed" in win.run.chip_gate.text() or "failed" in win.run.chip_gate.text())
print("GATE", repr(win.run.chip_gate.text()), "start gate:", repr(win.run.lbl_start_gate.text()))
shot("checked", "Run")
assert "Check passed" in win.run.chip_gate.text(), win.run.chip_gate.text()
wait(0.5)
assert "refused" not in win.run.lbl_start_gate.text(), win.run.lbl_start_gate.text()
s = b.snapshot
print("DIAG tool", s.tool, "tlo", s.offsets.tool_length_in, "g54", s.offsets.wcs[0], "machine", [a.machine_in for a in s.axes], "work", [a.work_in for a in s.axes], "units", s.program_units)
print("TOOLS", s.tools)
if shift:
    assert s.program_state is ProgramState.IDLE and not s.fault_reason
    assert s.pending_start_request == req0 + 1
    staged = Path(s.program_file)
    reviewed = Path(DEMO).read_bytes()
    assert staged.read_bytes() == reviewed
    print("SHIFT staged", sha256(reviewed).hexdigest())
step("panel Cycle Start")
# The checked screenshot can span multiple normal polling periods.
# Observe two new usable samples before making the single panel request.
for _ in range(2):
    before = b.snapshot.sequence
    assert wait(10, lambda s: s.sequence > before and not mdi_block_reason(s)
                and not win.gate.start_block_reason(s)), win.run.chip_gate.text()
press_panel("cycle-start")
assert wait(10, lambda s: s.program_state is ProgramState.RUNNING), (
    b.snapshot.program_state, win.run.lbl_start_gate.text(), b.snapshot.messages)
if shift:
    press_panel("cycle-pause")
    assert wait(10, lambda s: s.program_state is ProgramState.PAUSED and s.at_rest)
    held = b.snapshot
    xyz = tuple(a.machine_in for a in held.axes)
    print("SHIFT paused", held.program_line, xyz)
    shot("paused", "Run")
    wait(1)
    paused = b.snapshot
    assert paused.sequence > held.sequence and paused.program_state is ProgramState.PAUSED
    assert paused.at_rest and tuple(a.machine_in for a in paused.axes) == xyz
    assert paused.offsets == held.offsets and paused.tool == held.tool
    assert Path(paused.program_file) == staged and staged.read_bytes() == reviewed
    press_panel("cycle-start")
    assert wait(10, lambda s: s.program_state is ProgramState.RUNNING)
    print("SHIFT resumed", b.snapshot.program_line)
wait(2); shot("running", "Run")
assert wait(120, lambda s: s.program_state is ProgramState.IDLE and s.at_rest), b.snapshot.program_state
shot("finished", "Run")
s = b.snapshot
print("END machine", [round(a.machine_in, 5) for a in s.axes], "work", [round(a.work_in, 5) for a in s.axes])
print("MESSAGES", s.messages, "FAULT", s.fault_reason)
if shift:
    assert not s.fault_reason and s.spindle_dir == 0 and s.tool == 1
    assert Path(s.program_file) == staged and staged.read_bytes() == reviewed
    assert len(s.axes) == 3
    assert all(abs(a.work_in - v) < 1e-5 for a, v in zip(s.axes, (0.25, 0., 0.25)))
    assert sum(r.command == "run_program" for _, r, _ in b.command_log) == 1
    wait(1)
    click(win.ribbon.btn_power, "Machine Off")
    assert wait(5, lambda s: s.power.value == "off" and s.at_rest)
    print("SHIFT off", b.snapshot.power.value, "one program dispatch")
print("WALK OK")
b.close()
