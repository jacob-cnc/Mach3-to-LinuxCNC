"""Mock backend scenarios: the software-interface.md first demonstration."""

import pytest

from machine.cycle import ProgramState
from machine.interface import (
    CommandStatus, Freshness, OperatingMode, PowerState, ProbeInput, StatusInput,
    manual_block_reason,
)
from machine.jog import JogMode
from tests.conftest import ready, run


def test_starts_offline_estopped(mock):
    s = mock.poll()
    assert s.mode is OperatingMode.OFFLINE
    assert s.power is PowerState.ESTOP
    assert s.freshness is Freshness.FRESH
    assert s.program_units == "G20"


def test_sequence_increments_and_ids_unique(mock, clock):
    a = mock.poll().sequence
    b = run(mock, clock, 0.1).sequence
    assert b > a
    r1, r2 = mock.estop_reset(), mock.machine_on()
    assert r1.request_id != r2.request_id
    assert [r.status for _, r, _ in mock.command_log] == [CommandStatus.ACCEPTED] * 2


@pytest.mark.parametrize("detent,mode,counts,expect", [
    (1, JogMode.INCREMENTAL, 10, 0.001),
    (2, JogMode.INCREMENTAL, 10, 0.010),
    (3, JogMode.INCREMENTAL, 10, 0.100),
    (4, JogMode.INCREMENTAL, 3, 0.300),
])
def test_each_wheel_incremental_scale(mock, clock, detent, mode, counts, expect):
    ready(mock, clock)
    mock.panel_set_knob(detent)
    run(mock, clock, 0.3)                       # selector settles
    for axis in range(3):
        before = run(mock, clock, 0.05).axes[axis].machine_in
        mock.panel_turn(axis, counts if axis != 2 else -counts)
        s = run(mock, clock, 2.0)
        moved = s.axes[axis].machine_in - before
        want = expect if axis != 2 else -expect
        assert moved == pytest.approx(want, abs=1e-9), (axis, detent)


def test_incremental_completes_all_counts_even_when_fast(mock, clock):
    ready(mock, clock)
    mock.panel_set_knob(4)            # 0.1 in/count
    run(mock, clock, 0.3)
    mock.panel_turn(0, 20)            # 2.0 in at once, longer than one cycle
    s = run(mock, clock, 0.1)
    assert s.axes[0].moving
    s = run(mock, clock, 6.0)
    assert s.axes[0].machine_in == pytest.approx(2.0, abs=1e-9)


def test_velocity_mode_drops_unused_counts_when_wheel_stops(mock, clock):
    ready(mock, clock)
    assert mock.set_jog_mode(JogMode.VELOCITY).ok
    run(mock, clock, 0.05)
    mock.panel_set_knob(4)            # 0.04 in/count
    run(mock, clock, 0.3)
    mock.panel_turn(0, 100)           # asks for 4 in, wheel then stops
    s = run(mock, clock, 3.0)
    assert not s.axes[0].moving
    assert 0 < s.axes[0].machine_in < 1.0


def test_velocity_mode_faster_wheel_moves_faster(mock, clock):
    def travel(rate):
        from machine.mock_backend import MockBackend
        m = MockBackend(clock=clock)
        ready(m, clock)
        m.set_jog_mode(JogMode.VELOCITY)
        m.panel_set_knob(2)
        run(m, clock, 0.3)
        start = run(m, clock, 0.05).axes[0].machine_in
        for _ in range(25):           # 0.5 s of turning
            m.panel_turn(0, rate)
            run(m, clock, 0.02)
        return m.snapshot.axes[0].machine_in - start
    assert travel(4) > travel(1) > 0


def test_mode_change_while_moving_is_pending_then_applied(mock, clock):
    ready(mock, clock)
    mock.panel_set_knob(4)
    run(mock, clock, 0.3)
    mock.panel_turn(1, 10)
    run(mock, clock, 0.1)
    mock.set_jog_mode(JogMode.VELOCITY)
    s = run(mock, clock, 0.02)
    assert s.panel.jog_mode is JogMode.INCREMENTAL
    assert s.panel.pending_jog_mode is JogMode.VELOCITY
    s = run(mock, clock, 4.0)
    assert s.panel.jog_mode is JogMode.VELOCITY and s.panel.pending_jog_mode is None
    assert s.axes[1].machine_in == pytest.approx(1.0, abs=1e-9)  # increments finished


def test_no_deferred_counts_after_reenable(mock, clock):
    ready(mock, clock)
    mock.panel_set_knob(3)
    run(mock, clock, 0.3)
    mock.machine_off()
    run(mock, clock, 0.1)
    mock.panel_turn(0, 50)            # turned while off
    s = run(mock, clock, 0.5)
    assert "machine off" in s.panel.jog_block_reason
    mock.machine_on()
    s = run(mock, clock, 2.0)
    assert s.axes[0].machine_in == pytest.approx(0.0, abs=1e-12)


def test_wheel_rejected_while_program_running(mock, clock, tmp_path):
    ready(mock, clock)
    p = tmp_path / "a.ngc"
    p.write_text("G20 G90\nG1 X1 F6\nM2\n")
    mock.load_program(str(p))
    start_program(mock, clock)
    mock.panel_turn(1, 100)
    s = run(mock, clock, 0.5)
    assert s.axes[1].machine_in == pytest.approx(0.0)
    assert s.panel.jog_block_reason == "program active"


def start_program(mock, clock):
    mock.panel_buttons(start=False)
    run(mock, clock, 0.1)
    mock.panel_buttons(start=True)
    s = run(mock, clock, 0.1)
    mock.panel_buttons(start=False)
    assert s.pending_start_request > 0
    r = mock.run_program(s.pending_start_request)
    assert r.ok, r.reason
    return run(mock, clock, 0.05)


def test_held_start_pause_single_block_and_command_log(mock, clock, tmp_path):
    ready(mock, clock)
    p = tmp_path / "sq.ngc"
    p.write_text("G20 G90\nG1 X0.5 F30\nG1 Y0.5\nG1 X0\nG1 Y0\nM2\n")
    assert mock.load_program(str(p)).ok
    run(mock, clock, 0.1)
    # Fresh press -> request; GUI dispatches once; duplicate dispatch rejected.
    mock.panel_buttons(start=True)
    s = run(mock, clock, 0.1)
    req = s.pending_start_request
    assert req == 1
    assert mock.run_program(req).ok
    dup = mock.run_program(req)
    assert dup.status is CommandStatus.REJECTED
    # Held Start while running is ignored.
    s = run(mock, clock, 0.3)
    assert s.program_state is ProgramState.RUNNING
    mock.panel_buttons(start=False)
    # Pause -> hold, no resume from Pause.
    mock.panel_buttons(pause=True)
    s = run(mock, clock, 0.1)
    assert s.program_state is ProgramState.PAUSED
    mock.panel_buttons(pause=False)
    run(mock, clock, 0.1)
    mock.panel_buttons(pause=True)
    s = run(mock, clock, 0.1)
    assert s.program_state is ProgramState.PAUSED
    mock.panel_buttons(pause=False)
    run(mock, clock, 0.1)
    # Single block: Start resumes, then each press advances one block.
    mock.set_single_block(True)
    mock.panel_buttons(start=True)
    run(mock, clock, 0.1)
    mock.panel_buttons(start=False)
    s = run(mock, clock, 2.0)
    assert s.program_state is ProgramState.STEP_WAIT
    line = s.program_line
    mock.panel_buttons(start=True)
    run(mock, clock, 0.1)
    mock.panel_buttons(start=False)
    s = run(mock, clock, 2.0)
    assert s.program_state is ProgramState.STEP_WAIT
    assert s.program_line == line + 1
    # Finish without single block.
    mock.set_single_block(False)
    mock.panel_buttons(start=True)
    run(mock, clock, 0.1)
    mock.panel_buttons(start=False)
    s = run(mock, clock, 5.0)
    assert s.program_state is ProgramState.IDLE
    assert s.axes[0].machine_in == pytest.approx(0.0, abs=1e-9)
    names = [r.command for _, r, _ in mock.command_log]
    assert names.count("run_program") == 2


def test_start_held_from_power_up_is_not_a_press(clock):
    from machine.mock_backend import MockBackend
    m = MockBackend(clock=clock)
    m.panel_buttons(start=True)          # held before the first poll
    ready(m, clock)
    s = run(m, clock, 0.5)
    assert s.pending_start_request == 0
    m.panel_buttons(start=False)
    run(m, clock, 0.1)
    m.panel_buttons(start=True)
    assert run(m, clock, 0.1).pending_start_request == 1


def test_stale_data_blocks_commands(mock, clock):
    ready(mock, clock)
    mock.inject_stale(True)
    s = run(mock, clock, 0.1)
    assert s.freshness is Freshness.STALE
    r = mock.mdi("G0 X1")
    assert r.status is CommandStatus.REJECTED and "stale" in r.reason
    mock.panel_turn(0, 10)
    run(mock, clock, 0.5)
    mock.inject_stale(False)
    s = run(mock, clock, 1.0)
    assert s.freshness is Freshness.FRESH
    assert s.axes[0].machine_in == pytest.approx(0.0)   # stale counts not replayed


def test_reconnect_rebases_and_requires_fresh_start(mock, clock, tmp_path):
    ready(mock, clock)
    p = tmp_path / "a.ngc"
    p.write_text("G20\nG1 X0.1 F10\nM2\n")
    mock.load_program(str(p))
    mock.disconnect()
    s = run(mock, clock, 0.1)
    assert not s.connected and s.freshness is Freshness.MISSING
    assert mock.machine_on().status is CommandStatus.REJECTED
    mock.panel_turn(2, -40)
    mock.panel_buttons(start=True)                  # held through reconnect
    run(mock, clock, 0.2)
    mock.reconnect()
    s = run(mock, clock, 1.0)
    assert s.connected and s.pending_start_request == 0
    assert s.axes[2].machine_in == pytest.approx(0.0)


def test_command_timeout_is_reported(mock, clock):
    run(mock, clock, 0.05)
    mock.inject_command_timeout()
    r = mock.estop_reset()
    assert r.status is CommandStatus.TIMED_OUT


def test_missing_mandatory_status_blocks_and_never_permits(mock, clock):
    ready(mock, clock)
    mock.set_status("I14", StatusInput(present=False))
    s = run(mock, clock, 0.05)
    r = mock.mdi("G0 X1")
    assert r.status is CommandStatus.REJECTED and "I14 missing" in r.reason
    mock.set_status("I14", StatusInput(True, False, True))
    assert "I14 stale" in mock.mdi("G0 X1").reason
    mock.set_status("I14", StatusInput(True, True, None))
    assert "I14 unknown" in mock.mdi("G0 X1").reason
    mock.set_status("I14", StatusInput(True, True, True))
    assert mock.mdi("G0 X1").ok
    assert s.statuses["I14"].describe() == "missing"


def test_estop_chain_open_forces_estop(mock, clock):
    ready(mock, clock)
    mock.set_status("I09", StatusInput(True, True, False))
    s = run(mock, clock, 0.05)
    assert s.power is PowerState.ESTOP
    assert mock.estop_reset().status is CommandStatus.REJECTED


def test_missing_probes_do_not_block_manual_setup(mock, clock):
    ready(mock, clock)
    s = mock.snapshot
    assert not s.probes["I12"].present and not s.probes["I13"].present
    assert mock.touch_off(0, 0.0).ok
    assert mock.mdi("G0 X1").ok
    r = mock.probe_cycle("work")
    assert r.status is CommandStatus.REJECTED and "no work probe" in r.reason
    mock.set_probe("I13", ProbeInput(present=True))
    run(mock, clock, 3.0)                          # let the X move finish
    r = mock.probe_cycle("tool")
    assert "no tool in the spindle" in r.reason


def test_overrides_requested_vs_applied_and_invalid(mock, clock):
    ready(mock, clock)
    mock.panel_set_feed(1.0)
    s = run(mock, clock, 0.05)
    assert s.panel.feed.requested == pytest.approx(1.5)
    assert s.panel.feed.applied == pytest.approx(1.5) and s.panel.feed.valid
    mock.panel_set_rapid(None)              # no contact: invalid after settling
    s = run(mock, clock, 0.4)
    assert not s.panel.rapid.valid and s.panel.rapid_state == "invalid"
    assert s.panel.rapid.applied == pytest.approx(1.0)   # last valid held
    mock.panel_set_feed(None)
    s = run(mock, clock, 0.05)
    assert not s.panel.feed.valid and s.panel.feed.requested is None


def test_touch_off_sets_work_coordinates(mock, clock):
    ready(mock, clock)
    mock.mdi("G0 X2 Y1")
    run(mock, clock, 6.0)
    assert mock.touch_off(0, 0.0).ok
    s = run(mock, clock, 0.05)
    assert s.axes[0].work_in == pytest.approx(0.0)
    assert s.axes[0].machine_in == pytest.approx(2.0)


def test_metric_mdi_moves_inch_native(mock, clock):
    ready(mock, clock)
    assert mock.mdi("G21").ok
    assert mock.mdi("G0 X25.4").ok
    s = run(mock, clock, 6.0)
    assert s.program_units == "G21"
    assert s.axes[0].machine_in == pytest.approx(1.0)


def test_feed_hold_stays_on_path(mock, clock, tmp_path):
    ready(mock, clock)
    p = tmp_path / "x.ngc"
    p.write_text("G20 G90\nG1 X3 F30\nM2\n")
    mock.load_program(str(p))
    start_program(mock, clock)
    run(mock, clock, 1.0)
    mock.panel_buttons(pause=True)
    s = run(mock, clock, 1.0)
    assert s.program_state is ProgramState.PAUSED
    assert not s.axes[0].moving
    assert s.axes[1].machine_in == pytest.approx(0.0, abs=1e-12)
    assert s.axes[2].machine_in == pytest.approx(0.0, abs=1e-12)


def test_startup_overrides_are_100_percent_at_center_detent(mock, clock):
    s = run(mock, clock, 0.3)
    assert s.panel.feed.applied == pytest.approx(1.0)
    assert s.panel.spindle.applied == pytest.approx(1.0)
    assert s.panel.knob_detent == 2 and s.panel.rapid.applied == pytest.approx(1.0)


def test_selector_transition_holds_rapid_and_inhibits_wheels(mock, clock):
    ready(mock, clock)
    mock.panel_set_rapid(2)
    s = run(mock, clock, 0.4)
    assert s.panel.rapid.applied == pytest.approx(0.25)
    # Between throws: rapid holds 25 %, never jumps to maximum.
    mock.panel_set_rapid_contacts((False,) * 4)
    s = run(mock, clock, 0.1)
    assert s.panel.rapid_state == "settling" and s.panel.rapid.applied == pytest.approx(0.25)
    # Jog selector between throws: wheel counts are inhibited and discarded.
    mock.panel_set_knob_contacts((False,) * 4)
    mock.panel_turn(0, 20)
    s = run(mock, clock, 0.1)
    assert s.panel.knob_detent is None
    mock.panel_set_knob(3)
    s = run(mock, clock, 1.0)
    assert s.axes[0].machine_in == pytest.approx(0.0)
    # Two contacts closed persistently: invalid.
    mock.panel_set_knob_contacts((True, False, True, False))
    s = run(mock, clock, 0.4)
    assert s.panel.knob_state == "invalid"


def _start(mock, clock):
    mock.panel_buttons(start=True)
    s = run(mock, clock, 0.1)
    assert mock.run_program(s.pending_start_request).ok
    mock.panel_buttons(start=False)


def test_program_m6_waits_for_the_operator_and_g43_applies_length(mock, clock, tmp_path):
    ready(mock, clock)
    p = tmp_path / "tc.ngc"
    p.write_text("G20 G90\nS1000 M3\nT1 M6\nG4 P2\nG43 H1\nG0 X0.5\nM2\n")
    assert mock.load_program(str(p)).ok
    _start(mock, clock)
    s = run(mock, clock, 0.5)
    assert s.tool_change_request == 1
    assert s.program_state is ProgramState.RUNNING
    assert s.spindle_dir == 0                       # M6 stopped the spindle
    assert manual_block_reason(s)                   # manual control stays blocked
    s = run(mock, clock, 1.0)
    assert s.program_line == 3                      # held at the M6 line
    assert mock.confirm_tool_change(1).ok
    s = run(mock, clock, 0.2)
    assert s.tool == 1
    assert s.offsets.tool_length_in == 0.0          # M6 alone applies no length
    assert s.program_line == 4                      # dwelling
    s = run(mock, clock, 1.0)
    assert s.program_line == 4
    s = run(mock, clock, 3.0)
    assert s.program_state is ProgramState.IDLE
    assert s.offsets.tool_length_in == pytest.approx(1.0)


def test_program_m6_to_unknown_tool_stops_the_program(mock, clock, tmp_path):
    ready(mock, clock)
    p = tmp_path / "tc.ngc"
    p.write_text("G20 G90\nT42 M6\nG0 X0.5\nM2\n")
    assert mock.load_program(str(p)).ok
    _start(mock, clock)
    s = run(mock, clock, 0.3)
    assert s.program_state is ProgramState.IDLE
    assert s.tool_change_request is None


def test_reserved_throws_inhibit_wheels_and_hold_rapid(mock, clock):
    """Review C: throws 5-6 are blank. Jog: wheels inhibited, counts discarded,
    rebase on a valid throw. Rapid: holds the last value, never maximum."""
    ready(mock, clock)
    mock.panel_set_rapid(2)
    run(mock, clock, 0.4)
    for t in (5, 6):
        mock.panel_set_rapid(t)
        s = run(mock, clock, 0.4)
        assert s.panel.rapid_state == "reserved" and s.panel.rapid_code is None
        assert s.panel.rapid.applied == pytest.approx(0.25)
        assert not s.panel.rapid.valid
    for t in (5, 6):
        mock.panel_set_knob(t)
        s = run(mock, clock, 0.4)
        assert s.panel.knob_state == "reserved" and s.panel.knob_detent is None
        mock.panel_turn(0, 25)
        run(mock, clock, 0.3)
    mock.panel_set_knob(3)
    s = run(mock, clock, 1.0)
    assert s.panel.knob_state == "ok"
    assert s.axes[0].machine_in == pytest.approx(0.0)          # nothing replayed


def test_touch_off_refused_while_axes_move(mock, clock):
    """Found in SIM: a G10 L20 accepted mid-move stored a mid-move zero."""
    ready(mock, clock)
    assert mock.mdi("G0 X5").ok
    s = run(mock, clock, 0.1)
    assert not s.at_rest
    r = mock.touch_off(0, 0.0)
    assert r.status is CommandStatus.REJECTED and "moving" in r.reason
    run(mock, clock, 10.0)
    assert mock.touch_off(0, 0.0).ok
