"""LiveBackend against a real LinuxCNC running the SIM profile (config/sim).

Skipped unless the ``linuxcnc`` and ``hal`` Python modules and the
``linuxcnc`` launcher are available (a LinuxCNC 2.9 install or a
run-in-place build with ``scripts/rip-environment`` sourced). LinuxCNC
refuses to run as root, so run these as a normal user:

    tools/run_sim_tests.sh

The panel is driven with ``halcmd sets`` on the register signals, exactly
as the physical panel would drive them. Nothing here talks to hardware: the
SIM profile loops motion back in software.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

import pytest

linuxcnc = pytest.importorskip("linuxcnc")
pytest.importorskip("hal")
if shutil.which("linuxcnc") is None or shutil.which("halcmd") is None:
    pytest.skip("LinuxCNC launcher not on PATH", allow_module_level=True)
if os.geteuid() == 0:
    pytest.skip("LinuxCNC refuses to run as root", allow_module_level=True)

from machine.cycle import ProgramState  # noqa: E402
from machine.interface import CommandStatus, OperatingMode, PowerState  # noqa: E402
from machine.live_backend import LiveBackend  # noqa: E402
from machine.probing import SETTER_TOP_MARGIN_IN  # noqa: E402
from tests.panel_readback import check_panel  # noqa: E402

from tests.sim_session import headless, prepare_profile, record_profile  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INI = os.path.join(ROOT, "config", "sim", "industry-mill-sim.ini")

# The setter cycle retracts to SETTER_TOP_MARGIN_IN below the Z soft limit, not to
# the limit itself: commanding the limit exactly is refused by motion ("Exceeded
# POSITIVE soft limit", mill PC 2026-12-18). Read the limit from the INI so this
# follows the config rather than repeating it.
Z_MAX_IN = float(re.search(r"(?ms)^\[AXIS_Z\].*?^\s*MAX_LIMIT\s*=\s*([-\d.eE+]+)",
                           Path(INI).read_text(encoding="utf8")).group(1))
SETTER_TOP_IN = Z_MAX_IN - SETTER_TOP_MARGIN_IN
# G21 sends the top as 4-decimal mm, so the inch value comes back a little coarser
# than G20's: 0.0001 mm is 3.9e-6 in. One tolerance covers both encodings.
SETTER_TOP_TOL = 5e-6
DEMO = os.path.join(ROOT, "examples", "demo_pocket_outline.ngc")
TC_DEMO = os.path.join(ROOT, "examples", "demo_tool_change_part.ngc")


def halcmd(*args: str) -> str:
    return subprocess.run(["halcmd", *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def sets(sig: str, value) -> None:
    halcmd("sets", sig, str(value))


def gets(sig: str) -> str:
    return halcmd("gets", sig)


def getp(pin: str) -> str:
    return halcmd("getp", pin)


@pytest.fixture(scope="module")
def sim():
    """Start an isolated SIM session. Retain the private run for inspection."""
    run = Path(tempfile.mkdtemp(prefix="mill-sim-")).resolve()
    print(f"SIM evidence directory {run}")
    ini = prepare_profile(Path(INI).parent, run, os.environ.get("MILL_SIM_RESTART_VAR", ""))
    with headless(ini) as proc:
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                pytest.fail(f"LinuxCNC exited early, see {run / 'linuxcnc.log'}")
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
            pytest.fail(f"LinuxCNC SIM did not come up within 40 s, see {run}")
        yield ini


@pytest.fixture(scope="module")
def backend(sim):
    trace = os.environ.get("MILL_SIM_TRACE_ACK") == "1"
    events = []
    cls = LiveBackend
    if trace:
        from tests.sim_ack import save_trace, traced_class
        cls = traced_class(LiveBackend, events, sim.parents[2] / "ack-first.jsonl")
    b = cls(OperatingMode.SIM)
    try:
        assert b.connect_error == ""
        yield b
    finally:
        b.close()
        if trace:
            save_trace(sim.parents[2] / "ack.jsonl", events)


# Homing searches for the simulated switches (limits-sim.hal): up to ~15 s.
HOME_WAIT_S = 45


def poll_for(b, seconds: float, until=None):
    end = time.monotonic() + seconds
    s = b.poll()
    while time.monotonic() < end:
        s = b.poll()
        if until is not None and until(s):
            return s
        time.sleep(0.05)
    return s


def press(sig: str, b) -> None:
    """Press and release a debounced panel button (debounce is 30 ms)."""
    sets(sig, 1)
    try:
        down = poll_for(b, 0.15)
    finally:
        sets(sig, 0)
    up = poll_for(b, 0.15)
    for sample, expected in ((down, True), (up, False)):
        check_panel(sample)
        assert next(p.value for p in sample.hal_pins if p.name == sig) == expected


def ok(result) -> None:
    assert result.status is CommandStatus.ACCEPTED, result


def test_01_binds_every_gui_pin_without_disturbing_signals(backend):
    s = backend.poll()
    assert s.connected
    from machine.dry_run_hal import DRY_RUN_PINS
    from machine.live_backend import COMPOUND_PINS, GUI_PINS
    pins = GUI_PINS + DRY_RUN_PINS + COMPOUND_PINS   # SIM also attaches compound jog routing
    assert backend._bound == {name for name, _t, _d in pins}
    assert all(p.bound for p in s.hal_pins) and len(s.hal_pins) == len(pins)
    check_panel(s)
    # Attaching must not reset signals that only the sim (or panel) writes.
    assert gets("estop-ok-valid") == "TRUE"
    assert s.statuses["I09"].healthy is True
    assert s.statuses["I14"].healthy is True


def test_02_estop_reset_power_and_home(backend):
    poll_for(backend, 0.3)          # commands need a polled snapshot first
    ok(backend.estop_reset())
    ok(backend.machine_on())
    assert poll_for(backend, 1, lambda s: s.power is PowerState.ON).power is PowerState.ON
    ok(backend.home_all())
    # Homing moves: Z first to its top switch, then X and Y to their + end
    # switches (one switch per axis, limits-sim.hal). No axis reads homed
    # until its search ends.
    seen_moving = False
    end = time.monotonic() + HOME_WAIT_S
    while time.monotonic() < end:
        s = backend.poll()
        seen_moving |= not s.at_rest
        if s.all_homed and s.at_rest:
            break
        time.sleep(0.05)
    assert seen_moving and all(a.homed for a in s.axes)
    assert [a.machine_in for a in s.axes] == pytest.approx([15.5, 11.5, 0.0], abs=1e-6)
    for axis in "xyz":
        assert gets(f"sim-limit-{axis}") == "FALSE"            # pulled off the switch
    park_at_origin(backend)


def test_03_wheel_jogs_by_knob_scale(backend):
    ensure_on_and_homed(backend)
    s = poll_for(backend, 0.3)
    assert gets("jog-enable") == "TRUE"
    x0 = s.axes[0].machine_in
    sets("jog-select", 2)                      # 0.001 in per count
    sets("mpg-x", int(gets("mpg-x")) + 100)
    s = poll_for(backend, 2, lambda s: abs(s.axes[0].machine_in - x0 - 0.1) < 1e-6)
    assert s.axes[0].machine_in - x0 == pytest.approx(0.1, abs=1e-6)
    check_panel(s)


def test_04_invalid_knob_disables_wheels(backend):
    ensure_on_and_homed(backend)
    sets("jog-select", 0)
    poll_for(backend, 0.2)
    assert gets("jog-enable") == "FALSE"
    x0 = backend.poll().axes[0].machine_in
    sets("mpg-x", int(gets("mpg-x")) + 100)
    s = poll_for(backend, 0.5)
    assert s.axes[0].machine_in == pytest.approx(x0, abs=1e-9)
    sets("jog-select", 2)
    poll_for(backend, 0.2)
    # Counts turned while disabled are not replayed on re-enable.
    assert backend.poll().axes[0].machine_in == pytest.approx(x0, abs=1e-9)


def test_stale_poll_does_not_defer_mdi(backend):
    '''A stalled GUI cannot queue a unit change for the next fresh poll.'''
    from machine.interface import Freshness
    from machine.live_backend import STALE_AFTER_S

    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    before = backend.poll()
    original = before.program_units
    assert original in ("G20", "G21") and before.freshness is Freshness.FRESH
    target = "G21" if original == "G20" else "G20"
    try:
        time.sleep(STALE_AFTER_S + 0.2)
        refusal = backend.mdi(target)
        print("Delayed GUI", original, target, refusal)
        assert not refusal.ok and "machine data stale" in refusal.reason.lower()
        assert backend.command_log[-1][1] == refusal
        assert gets("mode-is-manual") == "TRUE"
        until = time.monotonic() + 1
        while True:
            current = backend.poll()
            assert current.freshness is Freshness.FRESH
            assert current.program_units == original and current.at_rest
            if time.monotonic() >= until:
                break
            time.sleep(0.02)
        assert gets("mode-is-manual") == "TRUE"
        print("Recovered without replay", current.program_units)
        backend.poll()
        mdi_wait(backend, target)
        assert backend.poll().program_units == target
        print("Explicit retry", target)
    finally:
        if backend.poll().program_units != original:
            mdi_wait(backend, original)
    assert backend.poll().program_units == original


def test_05_mdi_returns_to_manual_so_wheels_work(backend):
    ensure_on_and_homed(backend)
    ok(backend.mdi("G53 G0 X2 Y2 Z-1"))
    s = poll_for(backend, 15, lambda s: abs(s.axes[2].machine_in + 1) < 1e-6
                 and gets("mode-is-manual") == "TRUE")
    assert s.axes[2].machine_in == pytest.approx(-1.0, abs=1e-6)
    assert gets("jog-enable") == "TRUE"
    ok(backend.touch_off(2, 0.0))
    s = poll_for(backend, 3, lambda s: abs(s.axes[2].work_in) < 1e-6)
    assert s.axes[2].work_in == pytest.approx(0.0, abs=1e-6)


def test_06_start_is_a_request_the_gui_dispatches(backend):
    ensure_demo_datum(backend)
    ok(backend.load_program(DEMO))
    s = poll_for(backend, 1)
    before = s.pending_start_request
    # A run without a fresh panel request is refused.
    r = backend.run_program(before + 1)
    assert r.status is CommandStatus.REJECTED
    press("cycle-start", backend)
    s = poll_for(backend, 0.5)
    assert s.pending_start_request == before + 1
    ok(backend.run_program(s.pending_start_request))
    s = poll_for(backend, 3, lambda s: s.program_state is ProgramState.RUNNING)
    assert s.program_state is ProgramState.RUNNING


def test_07_pause_holds_and_start_resumes(backend, request):
    ensure_running(backend)
    display = os.environ.get("MILL_SIM_CHECK_DRO") == "1"
    press("cycle-pause", backend)
    s = poll_for(backend, 2, lambda s: s.program_state is ProgramState.PAUSED)
    assert s.program_state is ProgramState.PAUSED
    paused = poll_for(backend, 0.5)
    held = [a.machine_in for a in paused.axes]
    if display:
        assert paused.program_state is ProgramState.PAUSED
        request.getfixturevalue("qapp")
        from tests.endpoint_display import check_display
        check_display(paused)
    assert [a.machine_in for a in poll_for(backend, 0.5).axes] == pytest.approx(held, abs=1e-9)
    press("cycle-start", backend)
    s = poll_for(backend, 2, lambda s: s.program_state is ProgramState.RUNNING)
    assert s.program_state is ProgramState.RUNNING
    if display:
        check_display(s)
        print("P8.4 verified paused and resumed SIM readouts in IN and MM")


def test_08_single_block_steps_one_line_per_press(backend):
    ensure_running(backend)
    ok(backend.set_single_block(True))
    press("cycle-pause", backend)
    s = poll_for(backend, 2, lambda s: s.program_state is ProgramState.STEP_WAIT)
    assert s.program_state is ProgramState.STEP_WAIT
    line = s.program_line
    press("cycle-start", backend)
    s = poll_for(backend, 5, lambda s: s.program_state is ProgramState.STEP_WAIT
                 and s.program_line != line)
    assert s.program_line > line


def test_09_overrides_and_rapid_select_reach_halui(backend):
    try:
        sets("feed-override", 0.5)
        sets("rapid-select", 2)
        s = poll_for(backend, 0.3)
        assert s.panel.rapid.requested == pytest.approx(0.25)
        assert s.panel.feed.requested == pytest.approx(0.5)
        check_panel(s)
        assert float(getp("halui.feed-override.value")) == pytest.approx(0.5)
        assert float(getp("halui.rapid-override.value")) == pytest.approx(0.25)
        sets("rapid-select", 0)                    # open selector holds last value
        s = poll_for(backend, 0.3)
        check_panel(s)
        assert s.panel.rapid_code == 0 and not s.panel.rapid.valid
        assert float(getp("halui.rapid-override.value")) == pytest.approx(0.25)
    finally:
        sets("feed-override", 1.0)
        sets("rapid-select", 4)


def test_10_abort_then_idle_in_manual(backend):
    ensure_running(backend)                 # abort needs something to stop
    ok(backend.set_single_block(False))
    ok(backend.abort())
    s = poll_for(backend, 3, lambda s: s.program_state is ProgramState.IDLE
                 and gets("mode-is-manual") == "TRUE")
    assert s.program_state is ProgramState.IDLE
    assert gets("jog-enable") == "TRUE"


def test_11_estop_locks_motion(backend):
    ok(backend.estop())
    s = poll_for(backend, 1, lambda s: s.power is PowerState.ESTOP)
    assert s.power is PowerState.ESTOP
    assert backend.mdi("G0 X1").status is CommandStatus.REJECTED


def test_12_open_estop_chain_forces_estop_and_blocks_reset(backend):
    poll_for(backend, 0.3)          # commands need a polled snapshot first
    ok(backend.estop_reset())
    ok(backend.machine_on())
    assert poll_for(backend, 1, lambda s: s.power is PowerState.ON).power is PowerState.ON
    sets("estop-ok", 0)
    s = poll_for(backend, 1, lambda s: s.power is PowerState.ESTOP)
    assert s.power is PowerState.ESTOP
    assert s.statuses["I09"].healthy is False
    assert backend.estop_reset().status is CommandStatus.REJECTED
    sets("estop-ok", 1)
    s = poll_for(backend, 0.5)
    assert s.statuses["I09"].healthy is True
    # Contact recovery alone must not reset the controller.
    assert s.power is PowerState.ESTOP
    assert gets("restart-required") == "TRUE"
    assert gets("estop-enable") == "FALSE"
    ok(backend.estop_reset())
    s = poll_for(backend, 1, lambda s: s.power is PowerState.OFF)
    assert s.power is PowerState.OFF
    assert gets("restart-required") == "FALSE"
    assert gets("estop-enable") == "TRUE"
    assert gets("amp-pending") == "FALSE"
    ok(backend.machine_on())
    assert poll_for(backend, 1, lambda s: s.power is PowerState.ON).power is PowerState.ON
    assert gets("amp-pending") == "TRUE"


def ensure_on_and_homed(b):
    # A test that left a program running, paused or stepping (06-08) would
    # make every later command answer "program active".
    if b.poll().program_state in (ProgramState.RUNNING, ProgramState.PAUSED,
                                  ProgramState.STEP_WAIT):
        ok(b.set_single_block(False))
        ok(b.abort())
        poll_for(b, 5, lambda s: s.program_state is ProgramState.IDLE
                 and gets("mode-is-manual") == "TRUE")
    if b.poll().power is not PowerState.ON:
        ok(b.estop_reset())
        ok(b.machine_on())
        poll_for(b, 1, lambda s: s.power is PowerState.ON)
    if not b.poll().all_homed:
        ok(b.home_all())
        poll_for(b, HOME_WAIT_S, lambda s: s.all_homed and s.at_rest)
        park_at_origin(b)


def park_at_origin(b):
    """Homing ends at the + switches (X 15.5, Y 11.5, Z 0). The tests were
    written from machine X0 Y0, so park there after every home."""
    ok(b.mdi("G53 G0 X0 Y0"))
    poll_for(b, 60, lambda s: s.at_rest and abs(s.axes[0].machine_in) < 1e-6
             and abs(s.axes[1].machine_in) < 1e-6 and gets("mode-is-manual") == "TRUE")


# Tests 03-10 and 18 were written as one chain (02 powers on and homes, 06
# starts the demo, 14 loads tool 1). These helpers give each test its own
# preconditions so a changed-area subset (-k) runs the same as the full
# suite. In the full suite they are no-ops.
def ensure_demo_datum(b):
    """Homed Z sits at its top (Z0 machine): give the demo test_05's Z work
    zero so its Z+0.25 clearance moves stay inside the soft limits."""
    ensure_on_and_homed(b)
    if abs(b.poll().offsets.wcs[0][2]) > 1e-9:
        return                                  # test_05 (or a caller) set it
    ok(b.mdi("G53 G0 X2 Y2 Z-1"))
    poll_for(b, 15, lambda s: abs(s.axes[2].machine_in + 1) < 1e-6
             and gets("mode-is-manual") == "TRUE")
    ok(b.touch_off(2, 0.0))
    poll_for(b, 3, lambda s: abs(s.axes[2].work_in) < 1e-6)


def ensure_running(b):
    if b.poll().program_state in (ProgramState.RUNNING, ProgramState.PAUSED,
                                  ProgramState.STEP_WAIT):
        return
    ensure_demo_datum(b)
    ok(b.load_program(DEMO))
    poll_for(b, 1)
    press("cycle-start", b)
    s = poll_for(b, 0.5)
    ok(b.run_program(s.pending_start_request))
    poll_for(b, 3, lambda s: s.program_state is ProgramState.RUNNING)


def ensure_tool(b, number):
    if b.poll().tool == number:
        return
    ensure_on_and_homed(b)
    ok(b.change_tool(number))
    poll_for(b, 5, lambda s: s.tool_change_request == number)
    ok(b.confirm_tool_change(number))
    poll_for(b, 5, lambda s: s.tool == number and gets("mode-is-manual") == "TRUE")


def test_13_tool_table_add_edit_delete_through_the_file(sim, backend):
    from machine.interface import ToolEntry
    ensure_on_and_homed(backend)
    ok(backend.set_tool(ToolEntry(3, 1.75, 0.125, "1/8 flat")))
    s = poll_for(backend, 2, lambda s: any(t.number == 3 for t in s.tools))
    t3 = [t for t in s.tools if t.number == 3][0]
    assert t3.z_offset_in == pytest.approx(1.75) and t3.diameter_in == pytest.approx(0.125)
    assert t3.comment == "1/8 flat"
    ok(backend.set_tool(ToolEntry(1, 1.1, 0.25, "sim end mill placeholder")))
    s = poll_for(backend, 2, lambda s: any(t.number == 1 and abs(t.z_offset_in - 1.1) < 1e-9
                                           for t in s.tools))
    assert [t.z_offset_in for t in s.tools if t.number == 1] == [pytest.approx(1.1)]
    with open(sim.parent / "tool.tbl") as f:
        text = f.read()
    assert "T3 P3" in text and ";1/8 flat" in text
    ok(backend.delete_tool(3))
    s = poll_for(backend, 2, lambda s: all(t.number != 3 for t in s.tools))
    assert [t.number for t in s.tools] == [1]


def test_14_tool_change_applies_length(backend):
    ensure_on_and_homed(backend)
    ok(backend.change_tool(1))
    s = poll_for(backend, 5, lambda s: s.tool_change_request == 1)
    assert s.tool_change_request == 1                  # iocontrol waits for the operator
    poll_for(backend, 0.5)
    assert backend.poll().tool != 1                    # nothing completes by itself
    ok(backend.confirm_tool_change(1))
    s = poll_for(backend, 5, lambda s: s.tool == 1 and gets("mode-is-manual") == "TRUE")
    assert s.tool == 1 and s.tool_change_request is None
    assert gets("tool-changed") == "FALSE"             # handshake released
    # 1.1 after test_13's edit, 1.0 from the clean table when run alone.
    length = next(t.z_offset_in for t in s.tools if t.number == 1)
    assert s.offsets.tool_length_in == pytest.approx(length)
    assert backend.delete_tool(1).status is CommandStatus.REJECTED


def test_15_work_offsets_g10_and_select(backend):
    ensure_on_and_homed(backend)
    ok(backend.set_work_offset("G55", {0: 1.5, 1: -0.25}))
    s = poll_for(backend, 3, lambda s: s.offsets.wcs[1][:2] == pytest.approx((1.5, -0.25))
                 and gets("mode-is-manual") == "TRUE")
    assert s.offsets.wcs[1][:2] == pytest.approx((1.5, -0.25))   # from the parameter file
    assert not s.offsets.wcs_live[1]
    ok(backend.select_wcs("G55"))
    s = poll_for(backend, 3, lambda s: s.active_wcs == "G55")
    assert s.offsets.active_index == 1 and s.offsets.wcs_live[1]
    m = s.axes[0].machine_in
    assert s.axes[0].work_in == pytest.approx(m - 1.5 - s.offsets.g92[0])
    ok(backend.clear_g92())
    ok(backend.select_wcs("G54"))
    s = poll_for(backend, 3, lambda s: s.active_wcs == "G54")
    assert s.active_wcs == "G54"


def run_file(backend, tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text)
    os.chmod(p, 0o644)
    ok(backend.load_program(str(p)))
    poll_for(backend, 0.5)
    press("cycle-start", backend)
    s = poll_for(backend, 0.5)
    ok(backend.run_program(s.pending_start_request))
    poll_for(backend, 3, lambda s: s.program_state is ProgramState.RUNNING)
    # A program aborted by a soft limit also ends IDLE in manual: collect the
    # messages so a failed run is never compared as if it had finished.
    log = []

    def done(s):
        log.extend(s.messages)
        return s.program_state is ProgramState.IDLE and gets("mode-is-manual") == "TRUE"
    s = poll_for(backend, 30, done)
    assert not [m for m in log if "limit" in m.lower() or "invalid" in m.lower()], log
    return s


def test_16_inch_and_metric_programs_reach_identical_endpoints(backend, tmp_path_factory, request):
    """P8.4 fixture: 1.000 in and 25.400 mm are the same physical point."""
    ensure_on_and_homed(backend)
    tmp = tmp_path_factory.mktemp("units")
    s = run_file(backend, tmp, "inch.ngc",
                 "G20 G90 G54\nG53 G0 Z-0.5\nG53 G0 X1.000 Y0.500\nM2\n")
    inch_snapshot = s
    inch_end = [a.machine_in for a in s.axes]
    ok(backend.mdi("G53 G0 X3 Y3"))
    poll_for(backend, 10, lambda s: abs(s.axes[0].machine_in - 3) < 1e-6
             and gets("mode-is-manual") == "TRUE")
    try:
        s = run_file(backend, tmp, "metric.ngc",
                     "G21 G90 G54\nG53 G0 Z-12.7\nG53 G0 X25.400 Y12.700\nM2\n")
    finally:
        # M2 keeps G21 modal: later tests' MDI moves are written in inches.
        ok(backend.mdi("G20"))
        poll_for(backend, 3, lambda s: s.program_units == "G20")
    metric_end = [a.machine_in for a in s.axes]
    assert metric_end == pytest.approx(inch_end, abs=1e-6)
    assert inch_end == pytest.approx([1.0, 0.5, -0.5], abs=1e-6)
    if os.environ.get("MILL_SIM_CHECK_DRO") == "1":
        request.getfixturevalue("qapp")
        from tests.endpoint_display import check_display
        for snapshot in (inch_snapshot, s):
            check_display(snapshot)
        print("P8.4 verified both SIM endpoints in IN and MM, work and machine frames")


def test_17_offsets_set_in_g21_are_stored_in_inches(backend):
    ensure_on_and_homed(backend)
    ok(backend.mdi("G21"))
    s = poll_for(backend, 3, lambda s: s.program_units == "G21"
                 and gets("mode-is-manual") == "TRUE")
    assert s.program_units == "G21"
    ok(backend.set_work_offset("G56", {0: 1.0, 2: -0.25}))     # inches in, G21 active
    s = poll_for(backend, 3, lambda s: s.offsets.wcs[2][0] == pytest.approx(1.0)
                 and gets("mode-is-manual") == "TRUE")
    assert s.offsets.wcs[2][0] == pytest.approx(1.0)
    assert s.offsets.wcs[2][2] == pytest.approx(-0.25)
    ok(backend.touch_off(1, 0.5))                              # touch-off in G21 too
    s = poll_for(backend, 3, lambda s: abs(s.axes[1].work_in - 0.5) < 1e-6)
    assert s.axes[1].work_in == pytest.approx(0.5, abs=1e-6)
    ok(backend.mdi("G20"))
    poll_for(backend, 3, lambda s: s.program_units == "G20")


def test_18_guided_resume_program_runs_and_ends_where_the_full_program_does(
        backend, tmp_path_factory):
    from machine.resume import plan_resume
    ensure_on_and_homed(backend)
    ensure_tool(backend, 1)
    tmp = tmp_path_factory.mktemp("resume")
    ok(backend.mdi("G20"))                    # the moves below are in inches
    ok(backend.mdi("G53 G0 X3 Y3 Z-1.2"))
    poll_for(backend, 10, lambda s: abs(s.axes[2].machine_in + 1.2) < 1e-6
             and gets("mode-is-manual") == "TRUE")
    ok(backend.touch_off(0, 0.0))
    ok(backend.touch_off(1, 0.0))
    ok(backend.touch_off(2, 0.0))
    s = poll_for(backend, 3, lambda s: abs(s.axes[2].work_in) < 1e-6)
    with open(DEMO) as f:
        text = f.read()
    full = run_file(backend, tmp, "full.ngc", text)
    full_end = [a.machine_in for a in full.axes]
    ok(backend.mdi("G53 G0 Z0"))
    poll_for(backend, 10, lambda s: gets("mode-is-manual") == "TRUE" and s.at_rest)
    tools = {t.number: t for t in backend.poll().tools}
    s = backend.poll()
    plan = plan_resume(text, 12, tools, current_tool=s.tool,
                       tlo_active=abs(s.offsets.tool_length_in) > 1e-12)
    resumed = run_file(backend, tmp, "resume.ngc", plan.text)
    assert [a.machine_in for a in resumed.axes] == pytest.approx(full_end, abs=1e-6)
    assert not resumed.messages or all("error" not in m.lower() for m in resumed.messages)


def run_file_confirming(backend, tmp_path, name, text, limit_s=60.0):
    """run_file, confirming each tool change like the operator would."""
    p = tmp_path / name
    p.write_text(text)
    os.chmod(p, 0o644)
    ok(backend.load_program(str(p)))
    poll_for(backend, 0.5)
    press("cycle-start", backend)
    s = poll_for(backend, 0.5)
    ok(backend.run_program(s.pending_start_request))
    poll_for(backend, 3, lambda s: s.program_state is ProgramState.RUNNING)
    changes = []
    log = []
    end = time.monotonic() + limit_s
    while time.monotonic() < end:
        s = backend.poll()
        log += list(s.messages)
        if s.tool_change_request is not None:
            assert s.program_state is ProgramState.RUNNING   # held, not finished
            assert s.spindle_dir == 0                         # M6 stopped the spindle
            changes.append(s.tool_change_request)
            ok(backend.confirm_tool_change(s.tool_change_request))
            poll_for(backend, 3, lambda s: s.tool_change_request is None)
        if s.program_state is ProgramState.IDLE and gets("mode-is-manual") == "TRUE":
            assert not [m for m in log if "limit" in m or "invalid" in m], log
            return s, changes
        time.sleep(0.05)
    raise AssertionError(f"program did not finish: {s.program_state}")


def test_19_resume_changes_tool_through_the_handshake(backend, tmp_path_factory):
    """The resume preamble's T1 M6 waits for the operator like a program M6."""
    from machine.interface import ToolEntry
    from machine.resume import plan_resume
    ensure_on_and_homed(backend)
    tmp = tmp_path_factory.mktemp("resume_tc")
    ok(backend.set_tool(ToolEntry(2, 1.5, 0.125, "resume test")))
    poll_for(backend, 2, lambda s: any(t.number == 2 for t in s.tools))
    if backend.poll().tool != 1:
        ok(backend.change_tool(1))
        poll_for(backend, 5, lambda s: s.tool_change_request == 1)
        ok(backend.confirm_tool_change(1))
        poll_for(backend, 5, lambda s: s.tool == 1 and gets("mode-is-manual") == "TRUE")
    ok(backend.mdi("G53 G0 X3 Y3 Z-1.2"))
    poll_for(backend, 10, lambda s: abs(s.axes[2].machine_in + 1.2) < 1e-6
             and gets("mode-is-manual") == "TRUE")
    for axis in range(3):
        ok(backend.touch_off(axis, 0.0))
    poll_for(backend, 3, lambda s: abs(s.axes[2].work_in) < 1e-6)
    with open(TC_DEMO) as f:
        text = f.read()
    full, _ = run_file_confirming(backend, tmp, "full.ngc", text)
    full_end = [a.machine_in for a in full.axes]

    # T2 in the spindle: the resume has to bring T1 back.
    ok(backend.mdi("G53 G0 Z0"))
    poll_for(backend, 10, lambda s: gets("mode-is-manual") == "TRUE" and s.at_rest)
    ok(backend.change_tool(2))
    poll_for(backend, 5, lambda s: s.tool_change_request == 2)
    ok(backend.confirm_tool_change(2))
    s = poll_for(backend, 5, lambda s: s.tool == 2 and gets("mode-is-manual") == "TRUE")
    assert s.offsets.tool_length_in == pytest.approx(1.5)
    plan = plan_resume(text, 12, {t.number: t for t in s.tools}, current_tool=s.tool,
                       tlo_active=True)
    assert "T1 M6" in plan.preamble and "G43 H1" in plan.preamble
    resumed, changes = run_file_confirming(backend, tmp, "resume.ngc", plan.text)
    assert changes == [1]
    assert resumed.tool == 1
    assert [a.machine_in for a in resumed.axes] == pytest.approx(full_end, abs=1e-6)
    assert resumed.offsets.tool_length_in == pytest.approx(
        [t.z_offset_in for t in resumed.tools if t.number == 1][0])
    ok(backend.delete_tool(2))


# ---------------------------------------------------------------- review C
def test_20_reserved_and_out_of_range_selector_codes_never_select_maximum(backend):
    """Throws 5-6 (and any larger code) disable the wheels and hold rapid.
    mux_generic clamps an out-of-range selection to its last entry, so the
    HAL's last entries must be the invalid ones."""
    ensure_on_and_homed(backend)
    sets("jog-select", 2)
    sets("rapid-select", 2)
    poll_for(backend, 0.3)
    assert float(getp("halui.rapid-override.value")) == pytest.approx(0.25)
    for code in (5, 6, 7, 100):
        sets("jog-select", code)
        sets("rapid-select", code)
        s = poll_for(backend, 0.3)
        assert gets("jog-enable") == "FALSE", code
        assert float(getp("halui.rapid-override.value")) == pytest.approx(0.25), code
        assert s.panel.knob_detent is None and not s.panel.rapid.valid
        if code in (5, 6):
            assert s.panel.knob_state == "reserved" and s.panel.rapid_state == "reserved"
        x0 = s.axes[0].machine_in
        sets("mpg-x", int(gets("mpg-x")) + 50)
        assert poll_for(backend, 0.3).axes[0].machine_in == pytest.approx(x0, abs=1e-9)
    sets("jog-select", 2)
    sets("rapid-select", 4)
    s = poll_for(backend, 0.3)
    assert gets("jog-enable") == "TRUE" and s.panel.rapid_state == "ok"
    assert s.axes[0].machine_in == pytest.approx(x0, abs=1e-9)        # no replay


def mdi_wait(backend, text):
    ok(backend.mdi(text))
    poll_for(backend, 0.2)                      # let the move start
    # Wait for the move itself, not only manual mode: a long rapid from the
    # previous test's end point outlasts a 3 s mode check.
    poll_for(backend, 60, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")


def test_21_coolant_pins_are_unmapped_and_requests_are_prompts_only(backend):
    """Review D: both pumps manual; flood and mist bound to nothing."""
    ensure_on_and_homed(backend)
    for pin in ("iocontrol.0.coolant-flood", "iocontrol.0.coolant-mist"):
        line = halcmd("show", "pin", pin)
        assert "==>" not in line and "<==" not in line, line     # no signal linked
    mdi_wait(backend, "M8")
    mdi_wait(backend, "M7")
    s = backend.poll()
    assert s.flood_requested and s.mist_requested
    mdi_wait(backend, "M9")
    s = poll_for(backend, 1, lambda s: not s.flood_requested and not s.mist_requested)
    assert not s.flood_requested and not s.mist_requested


@pytest.mark.parametrize("how", ["abort", "machine_off", "estop", "end"])
def test_22_coolant_request_clears_and_stays_clear(backend, tmp_path_factory, how):
    ensure_on_and_homed(backend)
    if how == "end":
        tmp = tmp_path_factory.mktemp("flood")
        run_file(backend, tmp, "flood.ngc", "G20 G90\nM8\nG4 P0.2\nM2\n")
    else:
        mdi_wait(backend, "M8")
        assert backend.poll().flood_requested
        ok(getattr(backend, how)())
    s = poll_for(backend, 2, lambda s: not s.flood_requested)
    assert not s.flood_requested, how
    ensure_on_and_homed(backend)
    assert not poll_for(backend, 0.5).flood_requested, how


# ------------------------------------------------- R14 review (Codex, review B)
def _tools_1_and_2(backend):
    from machine.interface import ToolEntry
    tools = {t.number for t in backend.poll().tools}
    if 2 not in tools:
        ok(backend.set_tool(ToolEntry(2, 1.5, 0.125, "R14 test")))
        poll_for(backend, 2, lambda s: any(t.number == 2 for t in s.tools))


def _request(backend, number):
    ok(backend.change_tool(number))
    s = poll_for(backend, 5, lambda s: s.tool_change_request == number)
    assert s.tool_change_request == number
    return s


def test_23_back_to_back_m6_needs_a_confirm_for_each(backend, tmp_path_factory):
    """No change completes on a stale acknowledgement of the previous one."""
    ensure_on_and_homed(backend)
    _tools_1_and_2(backend)
    start_tool = backend.poll().tool
    first, second = (2, 1) if start_tool != 2 else (1, 2)
    tmp = tmp_path_factory.mktemp("r14")
    p = tmp / "two.ngc"
    p.write_text(f"G20 G90\nT{first} M6\nT{second} M6\nM2\n")
    os.chmod(p, 0o644)
    ok(backend.load_program(str(p)))
    poll_for(backend, 0.5)
    press("cycle-start", backend)
    s = poll_for(backend, 0.5)
    ok(backend.run_program(s.pending_start_request))
    poll_for(backend, 5, lambda s: s.tool_change_request == first)
    ok(backend.confirm_tool_change(first))
    s = poll_for(backend, 3, lambda s: s.tool_change_request == second
                 or s.program_state is ProgramState.IDLE)
    poll_for(backend, 1.0)
    s = backend.poll()
    assert s.tool == first, "second change completed without a confirm"
    assert s.tool_change_request == second
    assert s.program_state is ProgramState.RUNNING
    ok(backend.confirm_tool_change(second))
    s = poll_for(backend, 5, lambda s: s.program_state is ProgramState.IDLE
                 and gets("mode-is-manual") == "TRUE")
    assert s.tool == second


def test_24_start_and_pause_never_acknowledge(backend):
    ensure_on_and_homed(backend)
    _tools_1_and_2(backend)
    t = 2 if backend.poll().tool != 2 else 1
    before = backend.poll().tool
    _request(backend, t)
    sets("cycle-start", 1)                                  # held Start
    poll_for(backend, 0.5)
    press("cycle-pause", backend)
    sets("cycle-start", 0)
    s = poll_for(backend, 0.5)
    assert s.tool == before and s.tool_change_request == t
    assert gets("tool-changed") == "FALSE"
    ok(backend.abort())
    poll_for(backend, 3, lambda s: s.tool_change_request is None)


@pytest.mark.parametrize("how", ["abort", "estop"])
def test_25_abort_or_estop_cancels_and_nothing_completes_later(backend, how):
    ensure_on_and_homed(backend)
    _tools_1_and_2(backend)
    before = backend.poll().tool
    t = 2 if before != 2 else 1
    _request(backend, t)
    ok(getattr(backend, how)())
    s = poll_for(backend, 3, lambda s: s.tool_change_request is None)
    assert s.tool_change_request is None and s.tool == before
    r = backend.confirm_tool_change(t)                      # stale acknowledgement
    assert r.status is CommandStatus.REJECTED
    ensure_on_and_homed(backend)
    s = poll_for(backend, 1.0)
    assert s.tool == before and s.tool_change_request is None
    assert gets("tool-changed") == "FALSE"


def test_26_confirm_must_name_the_requested_tool(backend):
    """A prompt that changed underneath the operator is not acknowledged."""
    ensure_on_and_homed(backend)
    _tools_1_and_2(backend)
    before = backend.poll().tool
    t = 2 if before != 2 else 1
    other = 1 if t == 2 else 2
    _request(backend, t)
    r = backend.confirm_tool_change(other)
    assert r.status is CommandStatus.REJECTED and "requested" in r.reason
    assert backend.poll().tool == before
    ok(backend.confirm_tool_change(t))
    s = poll_for(backend, 5, lambda s: s.tool == t and gets("mode-is-manual") == "TRUE")
    assert s.tool == t


def test_27_gui_loss_and_reconnect_never_complete_a_change(backend):
    """GUI gone while M6 waits, and right after a confirm: nothing completes
    by itself, and the reattached GUI prompts again."""
    ensure_on_and_homed(backend)
    _tools_1_and_2(backend)
    before = backend.poll().tool
    t = 2 if before != 2 else 1
    _request(backend, t)
    backend.close()                                         # GUI lost while waiting
    time.sleep(1.0)
    st = linuxcnc.stat()
    st.poll()
    assert st.tool_in_spindle == before
    backend.__init__(OperatingMode.SIM)                     # GUI restarted
    assert backend.connect_error == ""
    s = poll_for(backend, 2, lambda s: s.tool_change_request == t)
    assert s.tool_change_request == t and s.tool == before  # prompts again
    ok(backend.confirm_tool_change(t))
    s = poll_for(backend, 5, lambda s: s.tool == t and gets("mode-is-manual") == "TRUE")
    # GUI lost right after a confirm, before it releases the acknowledgement:
    # the next M6 must still wait for a fresh confirm.
    ok(backend.change_tool(before if before else (1 if t == 2 else 2)))
    nxt = before if before else (1 if t == 2 else 2)
    poll_for(backend, 5, lambda s: s.tool_change_request == nxt)
    ok(backend.confirm_tool_change(nxt))
    backend._comp["tool-changed"] = True                    # freeze the ack high
    backend.close()
    poll_for_stat = time.monotonic() + 3
    while time.monotonic() < poll_for_stat:
        st.poll()
        if st.tool_in_spindle == nxt and st.task_mode == linuxcnc.MODE_MANUAL:
            break
        time.sleep(0.05)
    c = linuxcnc.command()
    c.mode(linuxcnc.MODE_MDI)
    c.wait_complete()
    c.mdi(f"T{t} M6")
    time.sleep(1.5)
    st.poll()
    assert st.tool_in_spindle == nxt, "a change completed on a stale acknowledgement"
    c.abort()
    c.wait_complete()
    backend.__init__(OperatingMode.SIM)
    assert backend.connect_error == ""
    poll_for(backend, 1.0)


def test_28_touch_off_refused_while_axes_move(backend):
    """Found with the GUI attached to SIM: a touch-off sent during a move
    stored wherever the axes happened to be."""
    ensure_on_and_homed(backend)
    ok(backend.mdi("G53 G0 X0 Y0 Z0"))
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    g54_before = backend.poll().offsets.wcs[0]
    ok(backend.mdi("G53 G0 X6 Y4 Z-2"))
    s = poll_for(backend, 2, lambda s: not s.at_rest)
    assert not s.at_rest
    r = backend.touch_off(0, 0.0)
    assert r.status is CommandStatus.REJECTED and "moving" in r.reason
    s = poll_for(backend, 15, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    assert s.offsets.wcs[0] == pytest.approx(g54_before)
    ok(backend.touch_off(0, 0.0))
    s = poll_for(backend, 3, lambda s: abs(s.offsets.wcs[0][0] - 6.0) < 1e-6)
    assert s.offsets.wcs[0][0] == pytest.approx(6.0)


def test_29_hal_lint_is_clean_with_the_gui_attached(backend):
    """P4.5: no duplicate writers, no unexpected writerless signals, every
    GUI pin linked by name, required links present, coolant unlinked (D),
    tool-change acknowledgement qualified (R15). No dead-end signals."""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location(
        "hal_lint", os.path.join(ROOT, "tools", "hal_lint.py"))
    hal_lint = importlib.util.module_from_spec(spec)
    sys.modules["hal_lint"] = hal_lint
    spec.loader.exec_module(hal_lint)
    backend.poll()
    from tests.sim_capture import capture_pair
    signals, pins = capture_pair(halcmd, os.environ.get("MILL_SIM_HAL_CAPTURE", ""))
    rep = hal_lint.lint(hal_lint.parse_signals(signals), hal_lint.parse_pins(pins))
    assert rep.errors == [], rep.text()
    assert rep.warnings == [], rep.text()


def _gate_settle(gate, b, seconds=25.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        s = b.poll()
        gate.poll(s)
        if not gate.checking:
            return s
        time.sleep(0.05)
    raise AssertionError("check did not finish")


def test_30_start_needs_a_current_interpreter_check_of_the_loaded_bytes(
        sim, backend, tmp_path_factory, monkeypatch):
    """P4.7: the controller loads a read-only snapshot of the exact bytes; a
    fresh Start in SIM needs a passing check (real rs274 + subset scan) of
    that snapshot under the current setup. A touch-off, a reload, a failing
    program or a run ending all withdraw it."""
    from gui.program_gate import ProgramGate
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("gate")))
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    mdi_wait(backend, "G10 L2 P1 X2 Y2 Z-1")
    mdi_wait(backend, "G54")
    gate = ProgramGate(backend)
    gate.poll(backend.poll())
    good = b"G20 G17 G90 G94\nG54\nG0 X1 Y1\nG1 X2 F20\nM2\n"
    ok(gate.load(good, "gate-good.ngc"))
    s = poll_for(backend, 3, lambda s: s.program_file == gate.loaded.path)
    gate.poll(s)
    assert open(gate.loaded.path, "rb").read() == good
    assert not os.access(gate.loaded.path, os.W_OK)
    assert "press Check" in gate.start_block_reason(s)
    record_profile(sim, "before-check")
    assert gate.begin_check(s) == ""
    s = _gate_settle(gate, backend)
    assert gate.start_block_reason(s) == "", gate.outcome.summary()
    # a touch-off changes the setup: the pass no longer applies
    ok(backend.touch_off(0, 0.0))
    s = poll_for(backend, 3, lambda s: abs(s.offsets.wcs[0][0] - 2.0) > 1e-6)
    gate.poll(s)
    assert "changed since the Check" in gate.start_block_reason(s)
    # a program outside the subset fails even if the interpreter accepts it
    ok(gate.load(good.replace(b"G0 X1 Y1", b"G0 X1 Y1\nG91 G0 X0.1\nG90"),
                 "gate-g91.ngc"))
    s = poll_for(backend, 3, lambda s: s.program_file == gate.loaded.path)
    gate.poll(s)
    assert gate.begin_check(s) == ""
    s = _gate_settle(gate, backend)
    assert gate.outcome.check.passed and not gate.outcome.subset.ok
    assert gate.start_block_reason(s).startswith("Check failed")
    # LIVE is never released by a check
    backend.mode = OperatingMode.LIVE
    try:
        assert "not released" in gate.start_block_reason(s)
    finally:
        backend.mode = OperatingMode.SIM


def _probe_settle(backend, seconds=40.0):
    return poll_for(backend, seconds, lambda s: not s.probe_busy and s.at_rest
                    and gets("mode-is-manual") == "TRUE")


def test_31_z_surface_probe_cycle_measures_in_linuxcnc(backend):
    """Probing slice 1: one MDI call of o<mill_probe_z> runs fast search,
    back-off, slow pass and retract inside LinuxCNC. The result is LinuxCNC's
    probed position in machine coordinates; nothing is written to an offset.
    A miss aborts with a message and leaves the modal state restored."""
    from machine.interface import ToolEntry
    from machine.probing import ProbeSettings
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    halcmd("setp", "sim-work-surface.in1", "-100")
    s = backend.poll()
    assert s.probes["I12"].present and not s.probes["I12"].active
    r = backend.probe_cycle("work", ProbeSettings())
    assert r.status is CommandStatus.REJECTED and "T99" in r.reason
    ok(backend.set_tool(ToolEntry(99, 2.5, 0.157, "work probe")))
    poll_for(backend, 2, lambda s: any(t.number == 99 for t in s.tools))
    _request(backend, 99)
    ok(backend.confirm_tool_change(99))
    s = poll_for(backend, 5, lambda s: s.tool == 99 and s.tool_change_request is None)
    assert s.offsets.tool_length_in == pytest.approx(2.5)
    mdi_wait(backend, "G53 G0 Z-0.5")
    poll_for(backend, 10, lambda s: s.at_rest)
    g54_before = backend.poll().offsets.wcs[0]
    try:
        # contact present before the start: refused
        halcmd("setp", "sim-work-surface.in1", "-0.4")
        s = poll_for(backend, 1, lambda s: s.probes["I12"].active)
        r = backend.probe_cycle("work", ProbeSettings())
        assert r.status is CommandStatus.REJECTED and "already reads contact" in r.reason
        # a part 0.7345 in below: measured where the comparator trips
        halcmd("setp", "sim-work-surface.in1", "-1.2345")
        poll_for(backend, 1, lambda s: not s.probes["I12"].active)
        # Lose GUI monitoring during the search while SIM continues normally.
        from machine.live_backend import STALE_AFTER_S
        lost = backend.probe_cycle("work", ProbeSettings())
        ok(lost)
        moving = poll_for(backend, 15, lambda s: s.axes[2].machine_in < -0.65)
        assert moving.probe_busy and moving.axes[2].machine_in < -0.65
        time.sleep(STALE_AFTER_S + 0.2)
        ended = _probe_settle(backend)
        invalid = ended.probe_result
        print("Monitoring gap", invalid, ended.axes[2].machine_in)
        assert invalid.request_id == lost.request_id and not invalid.ok
        assert "stale controller status" in invalid.error
        assert not invalid.machine_in and not invalid.contacts
        assert ended.offsets.wcs[0] == pytest.approx(g54_before)
        assert gets("probe-select") == "0"
        assert ended.axes[2].machine_in == pytest.approx(-1.1345, abs=2e-3)
        mdi_wait(backend, "G53 G0 Z-0.5")
        # A new request with continuous monitoring must still succeed.
        r = backend.probe_cycle("work", ProbeSettings())
        ok(r)
        assert "o<mill_probe> call [2] [-1]" in [a for _t, c, a in backend.command_log
                                          if c.request_id == r.request_id][0]
        s = _probe_settle(backend)
        res = s.probe_result
        assert res is not None and res.request_id == r.request_id, res
        assert res.ok and res.request_id != lost.request_id, res
        print("Fresh retry", res)
        assert res.machine_in[2] == pytest.approx(-1.2345, abs=2e-4)   # slow pass
        assert s.axes[2].machine_in == pytest.approx(res.machine_in[2] + 0.10, abs=2e-3)
        assert s.offsets.wcs[0] == pytest.approx(g54_before)            # nothing written
        # Controller-side abort after the fast hit, outside the GUI abort path.
        mdi_wait(backend, "G53 G0 Z-0.5")
        poll_for(backend, 10, lambda s: s.at_rest)
        r = backend.probe_cycle("work", ProbeSettings(latch_in=0.2, slow_in_min=0.1))
        ok(r)
        hit = poll_for(backend, 20, lambda s: s.axes[2].machine_in < -1.22)
        assert hit.axes[2].machine_in < -1.22
        back = poll_for(backend, 10, lambda s: s.axes[2].machine_in > -1.08)
        assert back.probe_busy and back.axes[2].machine_in > -1.08
        backend._cmd.abort()
        s = _probe_settle(backend)
        res = s.probe_result
        print("Interrupted slow approach", res, s.axes[2].machine_in)
        assert res.request_id == r.request_id and not res.ok and not res.machine_in
        assert s.offsets.wcs[0] == pytest.approx(g54_before)
        # Retract is longer than the fast backoff. Interrupt only after
        # passing the backoff point on the way out of the slow touch.
        mdi_wait(backend, "G53 G0 Z-0.5")
        poll_for(backend, 10, lambda s: s.at_rest)
        r = backend.probe_cycle("work", ProbeSettings(retract_in=0.4))
        ok(r)
        hit = poll_for(backend, 20, lambda s: s.axes[2].machine_in < -1.22)
        assert hit.axes[2].machine_in < -1.22
        leaving = poll_for(backend, 15, lambda s: s.axes[2].machine_in > -1.12)
        assert leaving.probe_busy and -1.12 < leaving.axes[2].machine_in < -0.95
        backend._cmd.abort()
        s = _probe_settle(backend)
        res = s.probe_result
        print("Interrupted retract", res, s.axes[2].machine_in)
        assert s.axes[2].machine_in < -0.85 and s.probes["I12"].active is False
        assert res.request_id == r.request_id and not res.ok and not res.machine_in
        assert s.offsets.wcs[0] == pytest.approx(g54_before)
        # a miss: no part within the 1 in search
        mdi_wait(backend, "G53 G0 Z-0.5")
        poll_for(backend, 10, lambda s: s.at_rest)
        halcmd("setp", "sim-work-surface.in1", "-100")
        r = backend.probe_cycle("work", ProbeSettings())
        ok(r)
        s = _probe_settle(backend)
        res = s.probe_result
        assert res.request_id == r.request_id and not res.ok
        assert "no contact" in res.error.lower(), res
        assert s.axes[2].machine_in == pytest.approx(-1.5, abs=1e-3)
        # modal state restored: an absolute move goes where it says
        mdi_wait(backend, "G0 X1 Y1")
        s = poll_for(backend, 10, lambda s: s.at_rest)
        assert s.axes[0].work_in == pytest.approx(1.0, abs=1e-6)
    finally:
        halcmd("setp", "sim-work-surface.in1", "-100")
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        mdi_wait(backend, "G53 G0 Z0")
        poll_for(backend, 10, lambda s: s.at_rest)
        _request(backend, 1)
        ok(backend.confirm_tool_change(1))
        poll_for(backend, 5, lambda s: s.tool == 1)


def test_32_x_and_y_edges_measure_contact_plus_tip_radius(backend):
    """Probing slice 2: single edges. The HAL block is the part grown by the
    tip radius (D 0.2 in): part X 3..5, Y 2..4, top Z -1.0 (machine). Each
    edge cycle trips 0.1 in short of the edge; the edge reads trip +/- r."""
    from machine.interface import ToolEntry
    from machine.probing import ProbeSettings, proposed_work_offset
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    ok(backend.set_tool(ToolEntry(99, 2.5, 0.2, "work probe")))
    poll_for(backend, 2, lambda s: any(t.number == 99 and t.diameter_in == 0.2
                                       for t in s.tools))
    _request(backend, 99)
    ok(backend.confirm_tool_change(99))
    poll_for(backend, 5, lambda s: s.tool == 99 and s.tool_change_request is None)
    for pin, v in (("sim-block-x.min", 2.9), ("sim-block-x.max", 5.1),
                   ("sim-block-y.min", 1.9), ("sim-block-y.max", 4.1),
                   ("sim-work-surface.in1", -1.0)):
        halcmd("setp", pin, str(v))
    try:
        cases = (("x_plus", (2.0, 3.0), 0, 3.0), ("x_minus", (6.0, 3.0), 0, 5.0),
                 ("y_plus", (4.0, 1.0), 1, 2.0), ("y_minus", (4.0, 5.0), 1, 4.0))
        for kind, (x, y), axis, edge in cases:
            mdi_wait(backend, "G53 G0 Z-0.5")
            poll_for(backend, 15, lambda s: s.at_rest)
            mdi_wait(backend, f"G53 G0 X{x} Y{y}")
            poll_for(backend, 30, lambda s: s.at_rest)
            mdi_wait(backend, "G53 G0 Z-1.2")
            s = poll_for(backend, 15, lambda s: s.at_rest)
            assert not s.probes["I12"].active
            r = backend.probe_cycle(kind, ProbeSettings())
            ok(r)
            s = _probe_settle(backend)
            res = s.probe_result
            assert res.request_id == r.request_id and res.ok, (kind, res)
            g92 = s.offsets.g92[axis]
            got = proposed_work_offset(kind, res.machine_in[axis], 2.5, g92, 0.0, 0.2)
            assert got + g92 == pytest.approx(edge, abs=3e-4), kind
    finally:
        for pin, v in (("sim-block-x.min", -100), ("sim-block-x.max", 100),
                       ("sim-block-y.min", -100), ("sim-block-y.max", 100),
                       ("sim-work-surface.in1", -100)):
            halcmd("setp", pin, str(v))
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        mdi_wait(backend, "G53 G0 Z0")
        poll_for(backend, 15, lambda s: s.at_rest)
        _request(backend, 1)
        ok(backend.confirm_tool_change(1))
        poll_for(backend, 5, lambda s: s.tool == 1)


@pytest.mark.parametrize("units", ["G20", "G21"])
@pytest.mark.parametrize("fault", ["early", "stuck", "retrip"])
def test_setter_contact_fault(backend, units, fault):
    from machine.probing import ProbeSettings
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    if backend.poll().tool != 1:
        _request(backend, 1)
        ok(backend.confirm_tool_change(1))
        poll_for(backend, 5, lambda s: s.tool == 1)
    cfg = backend.probe_config()
    assert cfg.setter_xy == (14.5, 10.5) and cfg.setter_zero_z == -3.5
    table = next(t.z_offset_in for t in backend.poll().tools if t.number == 1)
    mdi_wait(backend, "G53 G0 Z0")
    poll_for(backend, 30, lambda s: s.at_rest)
    previous = backend.poll().program_units
    try:
        mdi_wait(backend, units)
        poll_for(backend, 5, lambda s: s.program_units == units and s.at_rest)
        before = tuple(backend.poll().offsets.wcs[0])
        halcmd("setp", "sim-tool-setter.in1", "-0.02" if fault == "early" else "-2.25")
        poll_for(backend, 5, lambda s: not s.probes["I13"].active)
        request = backend.probe_cycle("tool", ProbeSettings())
        ok(request)
        if fault == "stuck":
            # Latch the signal on the slow pass and keep it through the retract.
            poll_for(backend, 60, lambda s: s.axes[2].machine_in < -2.23)
            last = backend.poll().axes[2].machine_in
            rising = False
            end = time.monotonic() + 15
            while time.monotonic() < end:
                z = backend.poll().axes[2].machine_in
                if z > last + 1e-4:
                    rising = True
                elif rising and z < last - 1e-5:
                    break
                last = z
                time.sleep(0.02)
            else:
                pytest.fail("Slow approach was not observed")
            halcmd("setp", "sim-tool-setter.in1", "10")
        elif fault == "retrip":
            # Wait beyond the short backoff so only the final return is affected.
            hit = poll_for(backend, 60, lambda s: s.axes[2].machine_in < -2.23)
            assert hit.axes[2].machine_in < -2.23
            leaving = poll_for(backend, 15, lambda s: s.axes[2].machine_in > -2.0)
            assert leaving.probe_busy and leaving.axes[2].machine_in < -0.5
            halcmd("setp", "sim-tool-setter.in1", "10")
        s = _probe_settle(backend, 90)
        result = s.probe_result
        assert s.program_units == units
        print("Setter", fault, units, result, s.axes[2].machine_in)
        assert result.request_id == request.request_id and not result.ok
        assert not result.machine_in
        assert s.offsets.wcs[0] == pytest.approx(before)
        if fault == "retrip":
            assert "non-probe move" in result.error.lower()
            assert -2.0 < s.axes[2].machine_in < 0.0
        else:
            error = "did not release" if fault == "stuck" else "insufficient backoff"
            assert error in result.error.lower()
            assert s.axes[2].machine_in == pytest.approx(SETTER_TOP_IN, abs=SETTER_TOP_TOL)
        if fault != "early":
            assert s.probes["I13"].active
            assert not backend.probe_cycle("tool", ProbeSettings()).ok
        assert next(t.z_offset_in for t in s.tools if t.number == 1) == pytest.approx(table)
    finally:
        halcmd("setp", "sim-tool-setter.in1", "-100")
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        mdi_wait(backend, previous)


def test_33_tool_setter_measures_length_from_the_top(backend):
    """Probing slice 3 (proposal R18): o<mill_probe_tool> goes to the top of
    Z, over the setter (INI [PROBE] SETTER_X/Y), searches down and returns to
    the top. Length = trip - SETTER_ZERO_Z. Nothing is written to the table."""
    from machine.probing import ProbeSettings, measured_tool_length
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    if backend.poll().tool != 1:
        _request(backend, 1)
        ok(backend.confirm_tool_change(1))
        poll_for(backend, 5, lambda s: s.tool == 1)
    cfg = backend.probe_config()
    assert cfg.setter_xy == (14.5, 10.5) and cfg.setter_zero_z == -3.5
    table = next(t.z_offset_in for t in backend.poll().tools if t.number == 1)
    mdi_wait(backend, "G53 G0 X2 Y2 Z-0.5")
    poll_for(backend, 30, lambda s: s.at_rest)
    try:
        halcmd("setp", "sim-tool-setter.in1", str(-3.5 + 1.25))
        r = backend.probe_cycle("tool", ProbeSettings())
        ok(r)
        assert (f"o<mill_probe_tool> call [14.5000] [10.5000] "
                f"[{SETTER_TOP_IN:.4f}] [2.6000]") in \
            [a for _t, c, a in backend.command_log if c.request_id == r.request_id][0]
        s = _probe_settle(backend, 90)
        res = s.probe_result
        assert res.request_id == r.request_id and res.ok, res
        assert measured_tool_length(res.machine_in[2], cfg) == pytest.approx(1.25, abs=2e-4)
        assert s.axes[0].machine_in == pytest.approx(14.5, abs=1e-6)
        assert s.axes[2].machine_in == pytest.approx(SETTER_TOP_IN, abs=SETTER_TOP_TOL)
        assert next(t.z_offset_in for t in s.tools if t.number == 1) == pytest.approx(table)
        # Interrupt the final return after I13 has already released.
        r = backend.probe_cycle("tool", ProbeSettings())
        ok(r)
        hit = poll_for(backend, 40, lambda s: s.axes[2].machine_in < -2.23)
        assert hit.axes[2].machine_in < -2.23
        leaving = poll_for(backend, 15, lambda s: s.axes[2].machine_in > -2.0)
        assert leaving.probe_busy and -2.0 < leaving.axes[2].machine_in < -1.0
        backend._cmd.abort()
        s = _probe_settle(backend)
        res = s.probe_result
        print("Interrupted setter return", res, s.axes[2].machine_in)
        assert s.axes[2].machine_in < -0.5 and s.probes["I13"].active is False
        assert res.request_id == r.request_id and not res.ok and not res.machine_in
        assert next(t.z_offset_in for t in s.tools if t.number == 1) == pytest.approx(table)
        # a miss: the tool is too short to reach within the search
        halcmd("setp", "sim-tool-setter.in1", "-100")
        r = backend.probe_cycle("tool", ProbeSettings())
        ok(r)
        s = _probe_settle(backend, 90)
        assert not s.probe_result.ok and "tool setter: no contact" in \
            s.probe_result.error.lower(), s.probe_result
        assert s.axes[2].machine_in == pytest.approx(SETTER_TOP_IN, abs=SETTER_TOP_TOL)
    finally:
        halcmd("setp", "sim-tool-setter.in1", "-100")
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)


def test_34_bore_centre_from_four_contacts(backend):
    """Probing slice 4: one MDI call of o<mill_probe_bore> probes +X, -X,
    centres X, probes +Y, -Y, centres Y, and reports the four contacts in one
    DEBUG line. SIM pocket (tip-centre windows) X 4.0..6.0, Y 3.5..5.1:
    centre (5.0, 4.3), tip-centre widths 2.0 and 1.6."""
    from machine.interface import ToolEntry
    from machine.probing import ProbeSettings, fit_bore
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    ok(backend.set_tool(ToolEntry(99, 2.5, 0.2, "work probe")))
    poll_for(backend, 2, lambda s: any(t.number == 99 for t in s.tools))
    if backend.poll().tool != 99:
        _request(backend, 99)
        ok(backend.confirm_tool_change(99))
        poll_for(backend, 5, lambda s: s.tool == 99 and s.tool_change_request is None)
    mdi_wait(backend, "G53 G0 Z0")
    poll_for(backend, 15, lambda s: s.at_rest)
    mdi_wait(backend, "G53 G0 X4.8 Y4.4")              # roughly central
    poll_for(backend, 30, lambda s: s.at_rest)
    for pin, v in (("sim-pocket-x.min", 4.0), ("sim-pocket-x.max", 6.0),
                   ("sim-pocket-y.min", 3.5), ("sim-pocket-y.max", 5.1),
                   ("sim-pocket-top.in1", -0.8)):
        halcmd("setp", pin, str(v))
    try:
        mdi_wait(backend, "G53 G0 Z-1.0")               # tip below the top, inside
        s = poll_for(backend, 15, lambda s: s.at_rest)
        assert not s.probes["I12"].active
        r = backend.probe_cycle("bore", ProbeSettings(search_in=1.5))
        ok(r)
        s = _probe_settle(backend, 120)
        res = s.probe_result
        assert res.request_id == r.request_id and res.ok, res
        g = s.offsets.wcs[s.offsets.active_index]
        g92 = s.offsets.g92
        fit = fit_bore(res.contacts, 0.2)
        centre = [fit.centre_work[i] + g[i] + g92[i] for i in (0, 1)]
        assert centre == pytest.approx([5.0, 4.3], abs=3e-4)
        assert fit.diameter_x == pytest.approx(2.2, abs=3e-4)
        assert fit.diameter_y == pytest.approx(1.8, abs=3e-4)
        assert [s.axes[0].machine_in, s.axes[1].machine_in] == \
            pytest.approx([5.0, 4.3], abs=3e-4)              # ends at the centre
    finally:
        for pin, v in (("sim-pocket-x.min", -100), ("sim-pocket-x.max", 100),
                       ("sim-pocket-y.min", -100), ("sim-pocket-y.max", 100),
                       ("sim-pocket-top.in1", -100)):
            halcmd("setp", pin, str(v))
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        mdi_wait(backend, "G53 G0 Z0")
        poll_for(backend, 15, lambda s: s.at_rest)
        _request(backend, 1)
        ok(backend.confirm_tool_change(1))
        poll_for(backend, 5, lambda s: s.tool == 1)


def _change_to(backend, number):
    if backend.poll().tool == number:
        return
    _request(backend, number)
    ok(backend.confirm_tool_change(number))
    s = poll_for(backend, 5, lambda s: s.tool == number and gets("mode-is-manual") == "TRUE")
    assert s.tool == number


def test_35_a_temporary_setup_change_never_revives_a_pass(
        backend, tmp_path_factory, monkeypatch):
    """Codex b21393d, repeated in LinuxCNC: an M6 to another tool and back
    leaves the same identity as the pass, but the pass stays withdrawn. A
    Start held through a check is one request, refused, and nothing is
    dispatched when the check later passes; a new press is needed."""
    from gui.program_gate import ProgramGate
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("gate35")))
    ensure_on_and_homed(backend)
    _tools_1_and_2(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    _change_to(backend, 2)
    _change_to(backend, 1)                 # the checked state is "just after T1 M6"
    gate = ProgramGate(backend)
    gate.poll(backend.poll())
    ok(gate.load(b"G20 G17 G90 G94\nG54\nG0 X0.5 Y0.5\nM2\n", "gate-35.ngc"))
    s = poll_for(backend, 3, lambda s: s.program_file == gate.loaded.path)
    gate.poll(s)
    assert gate.begin_check(s) == ""
    s = _gate_settle(gate, backend)
    assert gate.start_block_reason(s) == "", gate.outcome.summary()
    approved = gate.passed
    # T2 then back to T1, the gate seeing every poll in between
    for number in (2, 1):
        _request(backend, number)
        ok(backend.confirm_tool_change(number))
        end = time.monotonic() + 5
        while time.monotonic() < end:
            s = backend.poll()
            gate.poll(s)
            if s.tool == number and gets("mode-is-manual") == "TRUE":
                break
            time.sleep(0.05)
        assert s.tool == number
    s = poll_for(backend, 1.0)
    gate.poll(s)
    assert gate.identity(s) == approved, "setup did not return to the checked state"
    assert "check again" in gate.start_block_reason(s)
    # Start held through a fresh check: one request, refused while checking
    before = s.pending_start_request
    sets("cycle-start", 1)
    try:
        s = poll_for(backend, 0.3)
        assert gate.begin_check(s) == ""
        assert s.pending_start_request == before + 1
        assert gate.start_block_reason(s) == "Check still running"
        s = _gate_settle(gate, backend)
        assert gate.start_block_reason(s) == "", gate.outcome.summary()
        s = poll_for(backend, 0.5)
        assert s.pending_start_request == before + 1      # held: no new request
        assert s.program_state is ProgramState.IDLE       # nothing dispatched itself
    finally:
        sets("cycle-start", 0)
    s = poll_for(backend, 0.3)
    assert s.pending_start_request == before + 1          # release is not a press
    press("cycle-start", backend)
    s = poll_for(backend, 0.5)
    assert s.pending_start_request == before + 2
    gate.poll(s)
    assert gate.start_block_reason(s) == ""
    ok(backend.run_program(s.pending_start_request))
    results = []
    gate.on_result = results.append
    seen_running = False
    end = time.monotonic() + 15
    while time.monotonic() < end:
        s = backend.poll()
        gate.poll(s)
        seen_running |= s.program_state is ProgramState.RUNNING
        if seen_running and s.program_state is ProgramState.IDLE \
                and gets("mode-is-manual") == "TRUE":
            break
        time.sleep(0.05)
    assert seen_running and s.program_state is ProgramState.IDLE
    assert results == []                                   # no mid-run "changed" report
    assert "press Check" in gate.start_block_reason(s)     # the run's end withdraws it


def _load_work_probe(backend):
    from machine.interface import ToolEntry
    ok(backend.set_tool(ToolEntry(99, 2.5, 0.157, "work probe")))
    poll_for(backend, 2, lambda s: any(t.number == 99 for t in s.tools))
    _change_to(backend, 99)


def test_36_probe_select_passes_only_the_selected_device(backend):
    """R17 (accepted): probe-select 0/1/2 latched for the cycle; only the
    selected device reaches motion.probe-input; a contact from the other one
    raises probe-fault, which aborts through halui even without the GUI, and
    the GUI discards the cycle. A probe that does not release after the
    retract measures nothing. Selection is back to 0 after every exit."""
    from machine.probing import ProbeSettings
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    for p in ("sim-work-surface.in1", "sim-tool-setter.in1"):
        halcmd("setp", p, "-100")
    _load_work_probe(backend)
    mdi_wait(backend, "G53 G0 Z-0.5")
    poll_for(backend, 10, lambda s: s.at_rest)
    g54_before = backend.poll().offsets.wcs[0]
    try:
        # idle (select 0): neither device reaches motion, no fault
        assert gets("probe-select") == "0"
        halcmd("setp", "sim-tool-setter.in1", "10")
        halcmd("setp", "sim-work-surface.in1", "10")
        poll_for(backend, 0.3)
        assert gets("probe-tool") == "TRUE" and gets("probe-work") == "TRUE"
        assert getp("motion.probe-input") == "FALSE"
        assert gets("probe-fault") == "FALSE"
        for p in ("sim-work-surface.in1", "sim-tool-setter.in1"):
            halcmd("setp", p, "-100")
        poll_for(backend, 1, lambda s: not s.probes["I12"].active
                 and not s.probes["I13"].active)
        # 1. setter contact during a work-probe search: aborted, nothing measured
        r = backend.probe_cycle("work", ProbeSettings())
        ok(r)
        s = poll_for(backend, 3, lambda s: s.axes[2].machine_in < -0.6)
        assert gets("probe-select") == "1"
        halcmd("setp", "sim-tool-setter.in1", "10")
        s = _probe_settle(backend)
        res = s.probe_result
        assert res.request_id == r.request_id and not res.ok, res
        assert "Tool setter (I13) contact during a work-probe cycle" in res.error
        assert s.axes[2].machine_in > -1.5 + 0.05                 # stopped mid-search
        assert gets("probe-select") == "0"
        assert s.offsets.wcs[0] == pytest.approx(g54_before)
        halcmd("setp", "sim-tool-setter.in1", "-100")
        poll_for(backend, 0.3)
        # 2. HAL alone: the GUI arms but does not follow the move; a setter
        # contact still aborts the G38.3 through probe-fault -> halui.abort
        mdi_wait(backend, "G53 G0 Z-0.5")
        poll_for(backend, 10, lambda s: s.at_rest)
        backend._comp["probe-select"] = 1
        try:
            ok(backend.mdi("G91 G38.3 Z-1 F10"))
            poll_for(backend, 3, lambda s: s.axes[2].machine_in < -0.6)
            halcmd("setp", "sim-tool-setter.in1", "10")
            s = poll_for(backend, 3, lambda s: s.at_rest and not s.axes[2].moving)
            z_stop = s.axes[2].machine_in
            poll_for(backend, 0.5)
            assert backend.poll().axes[2].machine_in == pytest.approx(z_stop, abs=1e-6)
            assert z_stop > -1.5 + 0.05                          # never reached the end
            assert gets("probe-fault") == "TRUE"
        finally:
            backend._comp["probe-select"] = 0
            halcmd("setp", "sim-tool-setter.in1", "-100")
            poll_for(backend, 0.5)
            mdi_wait(backend, "G90")
        assert gets("probe-fault") == "FALSE"
        # 3. failure to release: the work probe sticks during the slow pass
        mdi_wait(backend, "G53 G0 Z-0.5")
        poll_for(backend, 10, lambda s: s.at_rest)
        halcmd("setp", "sim-work-surface.in1", "-1.0")
        r = backend.probe_cycle("work", ProbeSettings())
        ok(r)
        went_up = False
        last = backend.poll().axes[2].machine_in
        end = time.monotonic() + 20
        while time.monotonic() < end:
            z = backend.poll().axes[2].machine_in
            if z > last + 1e-4:
                went_up = True                                   # the back-off
            elif went_up and z < last - 1e-5:
                break                                            # slow pass started
            last = z
            time.sleep(0.02)
        assert went_up
        halcmd("setp", "sim-work-surface.in1", "10")            # stuck from now on
        s = _probe_settle(backend)
        res = s.probe_result
        assert res.request_id == r.request_id and not res.ok, res
        assert "did not release" in res.error, res
        assert gets("probe-select") == "0"
        assert s.offsets.wcs[0] == pytest.approx(g54_before)
    finally:
        for p in ("sim-work-surface.in1", "sim-tool-setter.in1"):
            halcmd("setp", p, "-100")
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        mdi_wait(backend, "G90")
        mdi_wait(backend, "G53 G0 Z0")
        poll_for(backend, 10, lambda s: s.at_rest)
        _change_to(backend, 1)


def test_37_setter_calibration_with_the_reference_tool_is_a_proposal(sim, backend):
    """R18 (accepted): the reference tool (INI SETTER_REF_TOOL 98, length 3.0)
    is measured with the setter cycle; the GUI proposes SETTER_ZERO_Z = trip -
    3.0 and writes nothing (INI, tool table, offsets). A second known tool then
    measures its table length against the proposed zero (repeatability)."""
    from dataclasses import replace as _replace
    from machine.interface import ToolEntry
    from machine.probing import (SETTER_CAL, ProbeSettings, measured_tool_length,
                                 proposed_setter_zero)
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    cfg = backend.probe_config()
    assert (cfg.setter_ref_tool, cfg.setter_ref_length) == (98, 3.0)
    ini_path = backend.controller_files().ini_path
    ini_before = open(ini_path, "rb").read()
    ok(backend.set_tool(ToolEntry(98, 3.0, 0.5, "setter reference")))
    poll_for(backend, 2, lambda s: any(t.number == 98 for t in s.tools))
    _change_to(backend, 1)
    r = backend.probe_cycle(SETTER_CAL, ProbeSettings())
    assert r.status is CommandStatus.REJECTED and "T98" in r.reason
    _change_to(backend, 98)
    mdi_wait(backend, "G53 G0 Z-0.3")
    # Start above the trip height armed below. Parked under it, the setter
    # was already made, and the cycle's probe select could switch it onto the
    # probe input while the first retract was moving ("Probe tripped during
    # non-probe move", intermittent). Wait for the position, not just rest.
    s = poll_for(backend, 10, lambda s: s.at_rest
                 and abs(s.axes[2].machine_in + 0.3) < 1e-6)
    assert s.axes[2].machine_in == pytest.approx(-0.3, abs=1e-6)
    before = backend.poll()
    with open(sim.parent / "tool.tbl") as f:
        table_before = f.read()
    try:
        halcmd("setp", "sim-tool-setter.in1", "-0.4")        # 0.1 in above the INI zero
        r = backend.probe_cycle(SETTER_CAL, ProbeSettings())
        ok(r)
        s = _probe_settle(backend, 90)
        res = s.probe_result
        assert res.request_id == r.request_id and res.ok, res
        proposed = proposed_setter_zero(res.machine_in[2], cfg)
        assert proposed == pytest.approx(-3.4, abs=2e-4)
        assert s.axes[2].machine_in == pytest.approx(SETTER_TOP_IN, abs=SETTER_TOP_TOL)   # back at the top
        assert open(ini_path, "rb").read() == ini_before              # no INI write
        assert backend.probe_config().setter_zero_z == -3.5
        with open(sim.parent / "tool.tbl") as f:
            assert f.read() == table_before
        assert s.offsets.wcs == before.offsets.wcs                    # work zero kept
        # repeatability: T1 (table length) against the proposed zero
        _change_to(backend, 1)
        t1 = next(t.z_offset_in for t in backend.poll().tools if t.number == 1)
        halcmd("setp", "sim-tool-setter.in1", str(proposed + t1))
        r = backend.probe_cycle("tool", ProbeSettings())
        ok(r)
        s = _probe_settle(backend, 90)
        assert s.probe_result.ok, s.probe_result
        length = measured_tool_length(s.probe_result.machine_in[2],
                                      _replace(cfg, setter_zero_z=proposed))
        assert length == pytest.approx(t1, abs=4e-4)
        assert s.offsets.wcs == before.offsets.wcs
    finally:
        halcmd("setp", "sim-tool-setter.in1", "-100")
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        _change_to(backend, 1)


def test_38_tool_rewrite_keeps_full_precision_through_the_controller(sim, backend):
    """Codex a9fea4d..935e307 in LinuxCNC: a length from a metric entry and a
    negative offset are written with round-trip decimals, the controller reads
    back exactly those values, and the next edit is not refused as a
    disagreement. Other tools keep their dimensions."""
    from machine.interface import ToolEntry
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    _tools_1_and_2(backend)
    _change_to(backend, 1)                 # the loaded tool also sits in entry 0
    metric = 12.3456 / 25.4                         # 0.48604724409448817... in
    negative = -1.23456789012345
    others = {t.number: (t.z_offset_in, t.diameter_in) for t in backend.poll().tools
              if t.number not in (4, 5)}
    try:
        ok(backend.set_tool(ToolEntry(4, metric, 6.35 / 25.4, "metric entry")))
        s = poll_for(backend, 3, lambda s: any(t.number == 4 for t in s.tools))
        t4 = next(t for t in s.tools if t.number == 4)
        assert t4.z_offset_in == metric and t4.diameter_in == 6.35 / 25.4   # exact
        ok(backend.set_tool(ToolEntry(5, negative, 0.0625, "negative")))
        s = poll_for(backend, 3, lambda s: any(t.number == 5 for t in s.tools))
        t5 = next(t for t in s.tools if t.number == 5)
        assert t5.z_offset_in == negative
        with open(sim.parent / "tool.tbl") as f:
            text = f.read()
        numbers = [line.split()[0] for line in text.splitlines() if line.strip()]
        assert len(numbers) == len(set(numbers)), text             # one line per tool
        assert repr(metric)[:14] in text, text                     # not rounded to 6 places
        assert {t.number: (t.z_offset_in, t.diameter_in) for t in s.tools
                if t.number not in (4, 5)} == others
        # a further edit is accepted: file, cache and controller agree
        ok(backend.set_tool(ToolEntry(4, metric, 6.35 / 25.4, "metric entry, edited")))
        s = poll_for(backend, 3, lambda s: any(t.comment == "metric entry, edited"
                                               for t in s.tools))
        assert next(t for t in s.tools if t.number == 4).z_offset_in == metric
    finally:
        for n in (4, 5):
            if any(t.number == n for t in backend.poll().tools):
                backend.delete_tool(n)
                poll_for(backend, 3, lambda s, n=n: all(t.number != n for t in s.tools))


@pytest.mark.parametrize("units", ["G20", "G21"])
def test_39_swept_arc_bounds_from_real_interpreter_output(
        backend, tmp_path_factory, monkeypatch, units):
    """P4.7 (Codex 581ebbf asked for it in SIM): an XY arc whose end points are
    inside travel but whose sweep leaves it is rejected on the arc's own source
    line, and a fresh Start stays blocked. The mirrored arc that sweeps the
    other way, inside travel, passes. G54 = (1, 1, -2) machine; travel Y 0..11.5,
    so the CCW arc's bottom at work Y -1.5 (machine -0.5) is out of travel."""
    from gui.program_gate import ProgramGate
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("arc" + units)))
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    mdi_wait(backend, "G20")
    mdi_wait(backend, "G10 L2 P1 X1 Y1 Z-2")     # Z0 + tool length stays below the top
    mdi_wait(backend, "G54")
    k = 25.4 if units == "G21" else 1.0

    def prog(word):
        v = lambda x: f"{x * k:.4f}"            # noqa: E731
        return (f"{units} G17 G90 G94 G54 G91.1\nG0 X{v(1)} Y{v(0.5)} Z0\n"
                f"{word} X{v(5)} Y{v(0.5)} I{v(2)} J0 F{v(20)}\nG0 Z0\nM2\n").encode()

    gate = ProgramGate(backend)
    gate.poll(backend.poll())
    results = {}
    for word in ("G3", "G2"):                 # G3: CCW through the bottom; G2: the top
        ok(gate.load(prog(word), f"arc-{units}-{word}.ngc"))
        s = poll_for(backend, 3, lambda s: s.program_file == gate.loaded.path)
        gate.poll(s)
        assert gate.begin_check(s) == ""
        s = _gate_settle(gate, backend)
        results[word] = (gate.outcome, gate.start_block_reason(s))
    bad, why = results["G3"]
    assert bad.check.ok and bad.check.complete, bad.summary()
    assert [(a, n) for a, n, _ in bad.check.limit_problems] == [("Y", 3)], bad.summary()
    assert "Beyond travel" in why and "line 3" in why
    good, why = results["G2"]
    assert good.passed, good.summary()
    assert why == ""
    mdi_wait(backend, "G20")


def test_40_probe_calibration_on_a_ring_and_a_plane(backend):
    """PR2 (Codex decision): three bore passes in a ring of known ID (SIM
    pocket: tip-centre windows of ring 1.000 minus a true tip of 0.157); the
    first centres, the centred two give the effective tip diameter, agreeing
    within the repeat limit. Then the length from a plane at a known work Z.
    Nothing is written by measuring."""
    from machine.interface import ToolEntry
    from machine.probing import (CAL_PASSES, ProbeSettings, TIP_REPEAT_LIMIT_IN,
                                 probe_length_from_plane, tip_calibration)
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    ok(backend.set_tool(ToolEntry(99, 2.5, 0.2, "work probe")))
    poll_for(backend, 2, lambda s: any(t.number == 99 for t in s.tools))
    _change_to(backend, 99)
    mdi_wait(backend, "G53 G0 Z0")
    poll_for(backend, 15, lambda s: s.at_rest)
    mdi_wait(backend, "G53 G0 X4.95 Y4.33")
    poll_for(backend, 30, lambda s: s.at_rest)
    ring, tip = 1.0, 0.157
    r = (ring - tip) / 2
    for pin, v in (("sim-pocket-x.min", 5.0 - r), ("sim-pocket-x.max", 5.0 + r),
                   ("sim-pocket-y.min", 4.3 - r), ("sim-pocket-y.max", 4.3 + r),
                   ("sim-pocket-top.in1", -0.8)):
        halcmd("setp", pin, str(v))
    tools_before = {t.number: (t.z_offset_in, t.diameter_in) for t in backend.poll().tools}
    try:
        mdi_wait(backend, "G53 G0 Z-1.0")
        poll_for(backend, 15, lambda s: s.at_rest)
        passes = []
        for _ in range(CAL_PASSES):
            rq = backend.probe_cycle("bore", ProbeSettings(search_in=0.8))
            ok(rq)
            s = _probe_settle(backend, 120)
            assert s.probe_result.request_id == rq.request_id and s.probe_result.ok, \
                s.probe_result
            passes.append(s.probe_result.contacts)
        cal = tip_calibration(ring, passes)
        assert cal.proposed == pytest.approx(tip, abs=3e-4)
        assert cal.spread <= TIP_REPEAT_LIMIT_IN and cal.problem() == "", cal
        # length: G54 Z at machine -3, a plane that reads work Z 0.25
        for pin, v in (("sim-pocket-x.min", -100), ("sim-pocket-x.max", 100),
                       ("sim-pocket-y.min", -100), ("sim-pocket-y.max", 100),
                       ("sim-pocket-top.in1", -100)):
            halcmd("setp", pin, str(v))
        mdi_wait(backend, "G53 G0 Z-0.5")
        poll_for(backend, 15, lambda s: s.at_rest)
        mdi_wait(backend, "G10 L2 P1 Z-3")
        true_len = 2.2
        halcmd("setp", "sim-work-surface.in1", str(-3 + 0.25 + true_len))   # -0.55
        poll_for(backend, 0.5)
        rq = backend.probe_cycle("z_down", ProbeSettings())
        ok(rq)
        s = _probe_settle(backend)
        assert s.probe_result.ok, s.probe_result
        o = s.offsets
        length = probe_length_from_plane(s.probe_result.machine_in[2], 0.25,
                                         o.wcs[o.active_index][2], o.g92[2])
        assert length == pytest.approx(true_len, abs=2e-4)
        assert {t.number: (t.z_offset_in, t.diameter_in) for t in s.tools} == tools_before
    finally:
        for pin, v in (("sim-pocket-x.min", -100), ("sim-pocket-x.max", 100),
                       ("sim-pocket-y.min", -100), ("sim-pocket-y.max", 100),
                       ("sim-pocket-top.in1", -100), ("sim-work-surface.in1", -100)):
            halcmd("setp", pin, str(v))
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        mdi_wait(backend, "G53 G0 Z0")
        poll_for(backend, 15, lambda s: s.at_rest)
        _change_to(backend, 1)


def _block(xmin, xmax, ymin, ymax, top):
    for pin, v in (("sim-block-x.min", xmin), ("sim-block-x.max", xmax),
                   ("sim-block-y.min", ymin), ("sim-block-y.max", ymax),
                   ("sim-work-surface.in1", top)):
        halcmd("setp", pin, str(v))


@pytest.mark.parametrize("units", ["G20", "G21"])
def test_41_boss_and_corner_from_outside_under_the_clearance_rules(backend, units):
    """Codex boss/corner rules in LinuxCNC: guarded descent at each planned
    approach point, back away and M66-verified release before lifting, every
    traverse at the clearance Z. HAL block = part grown by the tip radius
    (0.2): a 2.0 boss at (5.0, 4.3), top at gauge Z -1.0. T99 2.5 long, G54
    zero: tip work Z = gauge - 2.5. Clearance -3.0, probing -3.8 (tip)."""
    from machine.interface import ToolEntry
    from machine.probing import (BOSS, CORNER, Outside, ProbeSettings, confirm_obstruction,
                                 corner_point, fit_boss)

    def st(o, top=-3.5):
        # the highest obstruction is the HAL block top (gauge -1.0 = tip -3.5)
        return ProbeSettings(outside=confirm_obstruction(o, backend.poll(), top))
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    ok(backend.set_tool(ToolEntry(99, 2.5, 0.2, "work probe")))
    poll_for(backend, 2, lambda s: any(t.number == 99 for t in s.tools))
    _change_to(backend, 99)
    mdi_wait(backend, "G20")
    mdi_wait(backend, "G10 L2 P1 X0 Y0 Z0")
    mdi_wait(backend, "G54")
    mdi_wait(backend, "G53 G0 Z-0.2")
    mdi_wait(backend, "G53 G0 X5.1 Y4.2")
    poll_for(backend, 30, lambda s: s.at_rest)
    mdi_wait(backend, units)
    poll_for(backend, 1)
    try:
        _block(3.9, 6.1, 3.2, 5.4, -1.0)
        poll_for(backend, 0.5)
        # Codex 176cf91 height rule, refused by the backend before any motion:
        # missing, equal (also via a metric-typed value) and above the clearance.
        before = [a.machine_in for a in backend.poll().axes]
        boss = Outside(2.0, 0.25, -3.8, -3.0)
        for o, text in ((ProbeSettings(outside=boss), "highest stock"),
                        (st(boss, -3.0), "must be above"),
                        (st(boss, -76.2 / 25.4), "must be above"),
                        (st(boss, -2.0), "must be above")):
            r = backend.probe_cycle(BOSS, o)
            assert not r.ok and text in r.reason, (o, r)
        # stale: entered, then the work frame changes (G92 Z)
        stale = st(boss)
        mdi_wait(backend, "G92.1")
        mdi_wait(backend, "G20")
        mdi_wait(backend, "G92 Z-0.1")
        mdi_wait(backend, units)
        poll_for(backend, 0.5)
        r = backend.probe_cycle(BOSS, stale)
        assert not r.ok and "enter it again" in r.reason, r
        mdi_wait(backend, "G92.1")
        poll_for(backend, 0.5)
        assert [a.machine_in for a in backend.poll().axes] == pytest.approx(before, abs=1e-6)
        assert gets("probe-select") == "0"
        r = backend.probe_cycle(BOSS, st(boss))
        ok(r)
        s = _probe_settle(backend, 200)
        res = s.probe_result
        assert res.request_id == r.request_id and res.ok, res
        fit = fit_boss(res.contacts, 0.2)
        assert fit.centre_work == (pytest.approx(5.0, abs=3e-4), pytest.approx(4.3, abs=3e-4))
        assert fit.diameter_x == pytest.approx(2.0, abs=3e-4)
        assert fit.diameter_y == pytest.approx(2.0, abs=3e-4)
        assert [a.machine_in for a in s.axes] == pytest.approx([5.0, 4.3, -0.5], abs=3e-4)
        assert s.offsets.wcs[0] == pytest.approx((0.0, 0.0, 0.0))     # nothing written
        # corner: front-left of a part from X 3, Y 2
        mdi_wait(backend, "G20")
        mdi_wait(backend, "G53 G0 X2.5 Y1.5")
        poll_for(backend, 30, lambda s: s.at_rest)
        mdi_wait(backend, units)
        _block(2.9, 9.0, 1.9, 9.0, -1.0)
        poll_for(backend, 0.5)
        r = backend.probe_cycle(CORNER, st(Outside(0.5, 0.25, -3.8, -3.0, (1, 1))))
        ok(r)
        s = _probe_settle(backend, 200)
        assert s.probe_result.ok, s.probe_result
        assert corner_point(s.probe_result.contacts, (1, 1), 0.2) == \
            (pytest.approx(3.0, abs=3e-4), pytest.approx(2.0, abs=3e-4))
        assert [a.machine_in for a in s.axes] == pytest.approx([2.5, 1.5, -0.5], abs=3e-4)
        # obstructed: the boss is bigger than entered; the descent stops on it
        mdi_wait(backend, "G20")
        mdi_wait(backend, "G53 G0 X5.0 Y4.3")
        poll_for(backend, 30, lambda s: s.at_rest)
        mdi_wait(backend, units)
        _block(3.7, 6.3, 3.0, 5.6, -1.0)
        poll_for(backend, 0.5)
        r = backend.probe_cycle(BOSS, st(Outside(2.0, 0.1, -3.8, -3.0)))
        ok(r)
        s = _probe_settle(backend, 200)
        assert not s.probe_result.ok and "obstructed" in s.probe_result.error.lower(), \
            s.probe_result
        assert s.axes[0].machine_in == pytest.approx(6.2, abs=3e-4)
        assert s.axes[2].machine_in == pytest.approx(-1.0, abs=0.01)    # on top, not lifted
        assert gets("probe-select") == "0"
    finally:
        _block(-100, 100, -100, 100, -100)
        if backend.poll().probe_busy:
            backend.abort()
            _probe_settle(backend)
        mdi_wait(backend, "G92.1")
        mdi_wait(backend, "G20")
        mdi_wait(backend, "G90")
        mdi_wait(backend, "G53 G0 Z0")
        poll_for(backend, 15, lambda s: s.at_rest)
        _change_to(backend, 1)


def test_42_command_log_with_a_controller_side_failure_and_unit_neutral_position(backend):
    """Codex P4.8 rows 'Command log' and 'Mode, position and jog' against
    LinuxCNC: a gate rejection, an MDI the GUI accepts but the interpreter
    refuses, and an accepted MDI keep distinct IDs; the interpreter's own
    error arrives as a controller message, once, and nothing is retried.
    The snapshot position is inches whatever the interpreter units."""
    from machine.interface import CommandStatus
    ensure_on_and_homed(backend)
    mdi_wait(backend, "G20")
    mdi_wait(backend, "G53 G0 X1.2345 Y2.5 Z-0.75")
    poll_for(backend, 15, lambda s: s.at_rest)
    s = poll_for(backend, 0.3)
    pose_g20 = [v for a in s.axes for v in (a.machine_in, a.work_in)]
    assert pose_g20[0::2] == pytest.approx([1.2345, 2.5, -0.75], abs=1e-6)
    mdi_wait(backend, "G21")
    s = poll_for(backend, 0.5, lambda s: s.program_units == "G21")
    assert s.program_units == "G21"
    assert [v for a in s.axes for v in (a.machine_in, a.work_in)] == \
        pytest.approx(pose_g20, abs=1e-9)
    mdi_wait(backend, "G20")

    seen = []
    backend.add_log_listener(lambda r, a: seen.append(r))
    ok(backend.machine_off())
    poll_for(backend, 1, lambda s: s.power is not PowerState.ON)
    rejected = backend.mdi("G0 X1")                     # gate: machine is off
    assert rejected.status is CommandStatus.REJECTED
    ok(backend.machine_on())
    poll_for(backend, 1, lambda s: s.power is PowerState.ON)
    failed = backend.mdi("G1 X1.5 F0")                  # accepted, refused by the interpreter
    ok(failed)
    msgs = []
    end = time.monotonic() + 3
    while time.monotonic() < end:
        msgs += backend.poll().messages
        time.sleep(0.05)
    assert len([m for m in msgs if "feed" in m.lower()]) == 1, msgs
    poll_for(backend, 3, lambda s: gets("mode-is-manual") == "TRUE")
    good = backend.mdi("G20")
    ok(good)
    poll_for(backend, 2)
    assert [(r.command, r.status) for r in seen] == [
        ("machine_off", CommandStatus.ACCEPTED), ("mdi", CommandStatus.REJECTED),
        ("machine_on", CommandStatus.ACCEPTED), ("mdi", CommandStatus.ACCEPTED),
        ("mdi", CommandStatus.ACCEPTED)]
    ids = [r.request_id for r in seen]
    assert len(set(ids)) == 5
    assert [rejected.request_id, failed.request_id, good.request_id] == [ids[1], ids[3], ids[4]]
    poll_for(backend, 1.5)
    assert len(seen) == 5                               # no retry, no extra request
    s = backend.poll()
    assert s.axes[0].machine_in == pytest.approx(1.2345, abs=1e-6)   # the F0 move never ran
    seen.clear()
    backend._log_listeners.pop()


def test_43_unhomed_machine_refuses_mdi_and_setup_but_allows_home_all(backend):
    """Codex fab5753 in LinuxCNC: powered but unreferenced, every MDI and
    coordinate-setup command is refused by the GUI before reaching the
    controller; Home All stays available and lifts the block."""
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    lc = backend._lc
    backend._cmd.mode(lc.MODE_MANUAL)
    backend._cmd.wait_complete()
    backend._cmd.teleop_enable(0)
    backend._cmd.wait_complete()
    backend._cmd.unhome(-1)
    backend._cmd.wait_complete()
    s = poll_for(backend, 5, lambda s: not any(a.homed for a in s.axes))
    assert s.power is PowerState.ON and not any(a.homed for a in s.axes)
    offsets = s.offsets
    n = len(backend.command_log)
    for r in (backend.mdi("G0 X1"), backend.set_work_offset("G54", {0: 1.0}),
              backend.select_wcs("G55"), backend.clear_g92(),
              backend.touch_off(0, 0.0), backend.change_tool(1)):
        assert not r.ok and "not homed" in r.reason, r
    assert len(backend.command_log) == n + 6
    s = poll_for(backend, 0.5)
    assert s.offsets == offsets and s.active_wcs == "G54"
    ok(backend.home_all())
    s = poll_for(backend, HOME_WAIT_S, lambda s: s.all_homed and s.at_rest)
    assert s.all_homed
    poll_for(backend, 5, lambda s: s.at_rest)
    mdi_wait(backend, "G20")


def test_44_limit_switch_stops_unhomed_motion(backend):
    """The single X+ limit/home switch (Jacob: one switch per axis, at the +
    end) stops an unhomed joint jog in LinuxCNC; homing clears it again."""
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    if backend.poll().program_state is not ProgramState.IDLE:
        ok(backend.abort())
        poll_for(backend, 5, lambda s: s.program_state is ProgramState.IDLE)
    mdi_wait(backend, "G53 G0 X15.3")                 # near the X+ switch
    poll_for(backend, 30, lambda s: s.at_rest and abs(s.axes[0].machine_in - 15.3) < 1e-6)
    lc, cmd = backend._lc, backend._cmd
    cmd.mode(lc.MODE_MANUAL)
    cmd.wait_complete()
    cmd.teleop_enable(0)
    cmd.wait_complete()
    cmd.unhome(0)
    cmd.wait_complete()
    poll_for(backend, 2, lambda s: not s.axes[0].homed)
    msgs = []
    cmd.jog(lc.JOG_CONTINUOUS, True, 0, 0.5)          # joint jog toward the X+ switch
    end = time.monotonic() + 5
    while time.monotonic() < end:
        s = backend.poll()
        msgs += s.messages
        if gets("sim-limit-x") == "TRUE" and s.at_rest:
            break
        time.sleep(0.05)
    cmd.jog(lc.JOG_STOP, True, 0)
    assert gets("sim-limit-x") == "TRUE"
    s = poll_for(backend, 1)
    msgs += s.messages
    assert s.axes[0].machine_in == pytest.approx(15.55, abs=0.02)   # stopped at the switch
    assert any("limit" in m.lower() for m in msgs), msgs
    # LinuxCNC drops machine power on a limit trip and refuses power while
    # the switch is made. Recovery: override limits (power on, jog away only),
    # jog the axis off the switch, then Home All. Homing straight away fails:
    # X's limit stays enforced while Z homes first.
    s = poll_for(backend, 1, lambda s: s.power is not PowerState.ON)
    assert s.power is not PowerState.ON
    if s.power is PowerState.ESTOP:
        ok(backend.estop_reset())
    ok(backend.machine_on())
    s = poll_for(backend, 1.5, lambda s: s.power is PowerState.ON)
    assert s.power is not PowerState.ON                       # refused on the switch
    ok(backend.override_limits())
    ok(backend.machine_on())
    s = poll_for(backend, 2, lambda s: s.power is PowerState.ON)
    assert s.power is PowerState.ON
    cmd.teleop_enable(0)
    cmd.wait_complete()
    cmd.jog(lc.JOG_INCREMENT, True, 0, -0.3, 0.2)           # off the switch (velocity sign = direction)
    poll_for(backend, 3, lambda s: gets("sim-limit-x") == "FALSE" and s.at_rest)
    assert gets("sim-limit-x") == "FALSE"
    ok(backend.home_all())
    s = poll_for(backend, HOME_WAIT_S, lambda s: s.all_homed and s.at_rest)
    assert s.all_homed and gets("sim-limit-x") == "FALSE"
    assert s.axes[0].machine_in == pytest.approx(15.5, abs=1e-6)
    park_at_origin(backend)


def test_45_interpreter_check_leaves_the_controller_tool_data_alone(sim, backend):
    """Standalone rs274 is a creator of LinuxCNC's shared tool data file
    ($HOME/.tool.mmap): it truncates it on start and unlinks it on exit.
    With the controller's HOME that killed milltask (SIGBUS) and every later
    command timed out. The check must run with a private HOME."""
    from machine.linuxcnc_files import read_ini
    from machine.program_check import check_program
    shared = Path(os.environ["HOME"]) / ".tool.mmap"
    before = shared.stat()
    for _ in range(3):
        r = check_program("G20\nG0 X1 Y1\nM2\n", read_ini(str(sim)))
        assert r.ok, r.summary()
    after = shared.stat()
    assert (after.st_ino, after.st_size) == (before.st_ino, before.st_size)
    ensure_on_and_homed(backend)
    ok(backend.mdi("G4 P0.1"))
    assert poll_for(backend, 5, lambda s: s.at_rest).tools is not None


@pytest.mark.skipif(not os.environ.get("MILL_SIM_CAM_DIR"), reason="optional retained CAM review")
def test_46_retained_cam_snapshot_checks(backend, tmp_path_factory, monkeypatch):
    """P4.7 isolated SIM only. Load and Check the reviewed LF bytes without Start."""
    from hashlib import sha256
    from gui.program_gate import ProgramGate
    from machine.interface import ToolEntry

    expected = {
        "plate-inch-v2-G20.txt": "0f63fe4ab83e313119fdadca3da6f68ea003a6589070ef4ff942351b230800ff",
        "plate-inch-v2-G21.txt": "dec08a6b39b376446681a5f239c53d8b3b80e7d6fa0445bca4a49a4dfd05b854",
        "plate-mm-v2-G20.txt": "b2df25ef3343dbe95449cd7e1b03b09356cf98dda36db790a8e28119c1bfbc47",
        "plate-mm-v2-G21.txt": "02a2c175ec224e5e0dd036e9e092e09a05d4da35549c46d5968c96300542876e",
    }
    root = Path(os.environ["MILL_SIM_CAM_DIR"])
    inputs = {name: (root / name).read_bytes() for name in expected}
    assert {k: sha256(v).hexdigest() for k, v in inputs.items()} == expected
    assert backend.mode is OperatingMode.SIM
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("cam")))
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")
    mdi_wait(backend, "G20 G90 G49 G54")
    mdi_wait(backend, "G10 L2 P1 X3 Y3 Z-2")
    for number, diameter in ((1, 0.125), (2, 0.25)):
        ok(backend.set_tool(ToolEntry(number, 1.0, diameter, "SIM plate")))
        def ready(s):
            return any(t.number == number and t.diameter_in == diameter
                       and t.z_offset_in == 1.0 for t in s.tools)
        assert ready(poll_for(backend, 5, ready))
    gate = ProgramGate(backend)
    gate.poll(backend.poll())
    for name, data in inputs.items():
        ok(gate.load(data, Path(name).with_suffix(".ngc").name))
        s = poll_for(backend, 5, lambda s: s.program_file == gate.loaded.path)
        gate.poll(s)
        assert s.program_file == gate.loaded.path
        assert gate.loaded.digest == expected[name]
        assert Path(s.program_file).read_bytes() == data
        assert "press Check" in gate.start_block_reason(s)
        assert gate.begin_check(s) == ""
        s = _gate_settle(gate, backend, seconds=60)
        assert gate.start_block_reason(s) == "", gate.outcome.summary()
        assert s.program_file == gate.loaded.path and Path(s.program_file).read_bytes() == data
        print("SIM CAM Check", name, expected[name], s.program_file, gate.outcome.summary())


DRILL = """%
G20 G90 G17 G54 G40 G49 G80 G94
T1 M6
G43 H1
M3 S1000
G0 X0.5 Y0.5 Z0.5
G99 G81 X0.5 Y0.5 Z-0.1 R0.1 F10
X1.0
G80
G98 G83 X0.5 Y1.0 Z-0.3 R0.1 Q0.1 F10
X1.0
X1.5
G80
G0 Z0.5
M5
M2
%
"""


def test_47_drilling_cycles_run_and_resume_at_the_second_g83_hole(backend, tmp_path_factory):
    """Native G81/G83 in the controller (SIM tester, 0db72a0): the full program
    runs, and a guided resume at the second G83 hole restates the cycle on its
    first line, restores G98, and ends where the full program does."""
    from machine.program_subset import scan
    from machine.resume import plan_resume
    ensure_on_and_homed(backend)
    ensure_tool(backend, 1)
    tmp = tmp_path_factory.mktemp("drill")
    ok(backend.mdi("G20"))
    ok(backend.mdi("G53 G0 X3 Y3 Z-1.2"))
    poll_for(backend, 10, lambda s: abs(s.axes[2].machine_in + 1.2) < 1e-6
             and gets("mode-is-manual") == "TRUE")
    for axis in range(3):
        ok(backend.touch_off(axis, 0.0))
    poll_for(backend, 3, lambda s: abs(s.axes[2].work_in) < 1e-6)
    tools = {t.number: t for t in backend.poll().tools}
    assert scan(DRILL, tools=set(tools)).ok, scan(DRILL, tools=set(tools)).summary()
    full, _ = run_file_confirming(backend, tmp, "drill.ngc", DRILL)
    full_end = [a.machine_in for a in full.axes]
    ok(backend.mdi("G53 G0 Z0"))
    poll_for(backend, 10, lambda s: gets("mode-is-manual") == "TRUE" and s.at_rest)
    lines = DRILL.splitlines()
    second = lines.index("X1.0", lines.index("G98 G83 X0.5 Y1.0 Z-0.3 R0.1 Q0.1 F10")) + 1
    s = backend.poll()
    plan = plan_resume(DRILL, second, tools, current_tool=s.tool,
                       tlo_active=abs(s.offsets.tool_length_in) > 1e-12)
    first = plan.body[0].upper().replace(" ", "")
    assert "G83" in first and "Z-0.3" in first and "R0.1" in first and "Q0.1" in first, plan.body[0]
    assert any("G98" in line.upper() for line in plan.preamble), plan.preamble
    sub = scan(plan.text, tools=set(tools), restart_preamble_lines=len(plan.preamble),
               spindle_tool=s.tool)
    assert sub.ok, sub.summary()
    resumed, _ = run_file_confirming(backend, tmp, "drill-resume.ngc", plan.text)
    assert [a.machine_in for a in resumed.axes] == pytest.approx(full_end, abs=1e-6)
    ok(backend.mdi("G53 G0 Z0"))
    poll_for(backend, 10, lambda s: gets("mode-is-manual") == "TRUE" and s.at_rest)


@pytest.mark.skipif(os.environ.get("MILL_SIM_WHEEL_RECOVERY") != "1",
                    reason="isolated SIM only, streamer takes over wheel signals")
def test_wheel_recovery_stream(backend):
    """Run alone in a fresh SIM session. No hardware writer may be present."""
    from machine.jog import JogMode
    assert backend.mode is OperatingMode.SIM
    ensure_on_and_homed(backend)
    ok(backend.set_jog_mode(JogMode.INCREMENTAL))
    sets("jog-select", 2)
    mdi_wait(backend, "G20 G90 G53 G0 X1 Y1 Z-1")
    start = (1., 1., -1.)
    def xyz():
        return tuple(a.machine_in for a in poll_for(backend, 0.5).axes[:3])

    assert xyz() == pytest.approx(start)
    assert gets("jog-enable") == "TRUE"
    halcmd("loadrt", "streamer", "depth=1000", "cfg=bsssb")
    halcmd("setp", "streamer.0.enable", "0")
    for i, name in enumerate(("wheel-data-valid", "mpg-x", "mpg-y", "mpg-z")):
        halcmd("net", name, f"streamer.0.pin.{i}")
    halcmd("loadrt", "sampler", "depth=1000", "cfg=bbbfff")
    halcmd("net", "trace-wheel", "streamer.0.pin.4", "sampler.0.enable")
    for i, name in enumerate(("wheel-data-valid", "jog-enable", "mill-jog-vel-mode",
                              "x-pos-cmd", "y-pos-cmd", "z-pos-cmd")):
        halcmd("net", name, f"sampler.0.pin.{i}")
    halcmd("addf", "streamer.0", "servo-thread", "1")
    halcmd("addf", "sampler.0", "servo-thread")

    def stream(data):
        subprocess.run(["halstreamer"], input=data, text=True, check=True, timeout=10)
        halcmd("setp", "streamer.0.enable", "1")
        pos = xyz()
        halcmd("setp", "streamer.0.enable", "0")
        return pos

    assert stream("0 21 -32 43 0\n0 55 -66 77 0\n") == pytest.approx(start)
    assert gets("jog-enable") == "FALSE"
    lost = backend.poll()
    assert lost.panel.jog_block_reason == "wheel data unavailable"
    assert all(p.value is None for p in lost.hal_pins if p.name.startswith("mpg-"))
    assert stream("1 -100 200 -300 0\n") == pytest.approx(start)
    assert gets("jog-enable") == "TRUE"
    restored = backend.poll()
    check_panel(restored)
    assert restored.panel.wheel_counts == (-100, 200, -300)
    assert stream("1 -99 199 -299 0\n") == pytest.approx((1.001, 0.999, -0.999))

    # Observe the first outage and recovery samples after motion runs.
    # Repeat with reversed counts so each mode gets a distinct baseline.
    baselines = []
    for mode, sign in ((JogMode.INCREMENTAL, 1), (JogMode.VELOCITY, -1)):
        ok(backend.set_jog_mode(mode))
        origin = xyz()
        assert backend.poll().panel.jog_mode == mode
        # Motor command coordinates can differ from machine coordinates.
        motor = tuple(float(gets(f"{axis}-pos-cmd")) for axis in "xyz")
        invalid = f"0 {20*sign} {-40*sign} {60*sign} 1"
        valid = f"1 {-80*sign} {90*sign} {-70*sign} 1"
        frames = [invalid] * 12 + [valid] * 88
        data = "\n".join(frames + [valid[:-1] + "0"]) + "\n"
        assert stream(data) == pytest.approx(origin)
        baselines.append((mode, motor))
    rows = subprocess.run(["halsampler", "-t", "-n", "200"], text=True,
                          capture_output=True, timeout=10, check=True).stdout.splitlines()
    assert len(rows) == 200 and getp("sampler.0.overruns") == "0"
    for batch, (mode, motor) in enumerate(baselines):
        for tick, row in enumerate(rows[batch*100:(batch+1)*100]):
            index, fresh, enabled, velocity, *coords = row.split()
            assert int(index) == tick + 100 * batch
            assert int(velocity) == (mode is JogMode.VELOCITY)
            assert int(fresh) == (tick >= 12)
            if tick <= 12 or tick >= 18:
                assert int(enabled) == (tick >= 18)
            assert tuple(map(float, coords)) == pytest.approx(motor, abs=1e-5)
        print(mode.value, "100 stationary command samples across outage and recovery")
    # A fresh stream must still jog in velocity mode after the new baseline.
    data = "".join(f"1 {80+i//10} {-90-i//10} {70+i//10} 0\n" for i in range(201))
    x, y, z = stream(data)
    assert x > origin[0] and y < origin[1] and z > origin[2]


def test_spindle_direction_screen(backend):
    """P7. A rejected reverse request must also leave a forward request intact."""
    ensure_on_and_homed(backend)
    poll_for(backend, 10, lambda s: s.at_rest and gets("mode-is-manual") == "TRUE")

    def observe(direction):
        s = backend.poll()
        pins = tuple(getp("spindle.0." + pin) for pin in ("on", "forward", "reverse"))
        print("Direction", s.spindle_dir, "HAL", pins, "interpreter", backend._stat.interp_state)
        assert s.spindle_dir == direction
        assert pins == (("TRUE", "TRUE", "FALSE") if direction else ("FALSE",) * 3)
        assert backend._stat.interp_state == backend._lc.INTERP_IDLE
        assert gets("mode-is-manual") == "TRUE"

    try:
        for direction in (0, 1):
            if direction:
                backend.poll()
                ok(backend.spindle(1, 1200))
                poll_for(backend, 5, lambda s: s.spindle_dir == 1)
            observe(direction)
            for text in (None, "S1200 M04", "M 0 4"):
                backend.poll()
                r = backend.mdi(text) if text else backend.spindle(-1, 1200)
                print("Refusal", text, r)
                assert not r.ok and "forward spindle only" in r.reason.lower()
                assert backend.command_log[-1][1] == r
                observe(direction)
    finally:
        backend.poll()
        ok(backend.spindle(0, 0))
        poll_for(backend, 5, lambda s: s.spindle_dir == 0)
    observe(0)
