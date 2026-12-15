"""P4.5: every command against an unavailable machine is refused.

The command list is taken from the MachineBackend interface itself, so a new
command that is not added to ARGS below fails ``test_every_command_is_covered``
instead of slipping past this check. "Unavailable" here means: link lost,
machine data stale, the controller never attached, or the INI profile does not
match the launch mode. In each case the command must come back REJECTED with
a reason, and nothing may reach the controller. E-stop is exempt: it is
always accepted locally (software-interface.md). Machine off and abort move
toward a safe state, so stale data does not block them, but with no link they
are refused rather than reported as done.
"""

import inspect

import pytest

from machine.interface import (
    CommandStatus, MachineBackend, OperatingMode, ToolEntry,
)
from machine.jog import JogMode
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import fake_linuxcnc, write_ini
from tests.conftest import ready, run

NOT_COMMANDS = {"snapshot", "poll", "poll_failed"}
ALWAYS_ACCEPTED = {"estop"}
STOPS = {"machine_off", "abort"}


def _args(tmp_path):
    prog = tmp_path / "p.ngc"
    prog.write_text("G20\nG0 X0\nM2\n")
    return {
        "estop": (), "estop_reset": (), "machine_on": (), "machine_off": (),
        "home_all": (), "override_limits": (), "set_jog_mode": (JogMode.VELOCITY,), "mdi": ("G0 X1",),
        "touch_off": (0, 0.0), "spindle": (1, 1000.0),
        "load_program": (str(prog),), "run_program": (1,), "abort": (),
        "set_single_block": (True,), "probe_cycle": ("z_down",),
        "set_tool": (ToolEntry(number=5, z_offset_in=1.0, diameter_in=0.25),),
        "delete_tool": (5,), "change_tool": (2,), "confirm_tool_change": (2,),
        "select_wcs": ("G55",), "set_work_offset": ("G54", {0: 1.0}),
        "clear_g92": (),
    }


def _commands():
    return sorted(
        name for name, fn in inspect.getmembers(MachineBackend, inspect.isfunction)
        if getattr(fn, "__isabstractmethod__", False) and name not in NOT_COMMANDS)


def test_every_command_is_covered(tmp_path):
    assert set(_commands()) == set(_args(tmp_path))


def _assert_refused(backend, tmp_path, sent=None, skip=()):
    for name, args in _args(tmp_path).items():
        if name in ALWAYS_ACCEPTED or name in skip:
            continue
        before = len(sent) if sent is not None else 0
        r = getattr(backend, name)(*args)
        assert r.status is CommandStatus.REJECTED, (name, r)
        assert r.reason, name
        if sent is not None:
            assert len(sent) == before, (name, sent[before:])


@pytest.mark.parametrize("condition", ["disconnected", "stale"])
def test_mock_refuses_every_command(mock, clock, tmp_path, condition):
    ready(mock, clock)
    if condition == "disconnected":
        mock.disconnect()
    else:
        mock.inject_stale(True)
    run(mock, clock, 0.1)
    stale = condition == "stale"
    _assert_refused(mock, tmp_path, skip=STOPS if stale else ())
    if stale:
        for name in sorted(STOPS):
            assert getattr(mock, name)().status is CommandStatus.ACCEPTED, name
    assert mock.estop().status is CommandStatus.ACCEPTED


def test_sim_without_controller_refuses_every_command(tmp_path):
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=None)
    b.poll()
    _assert_refused(b, tmp_path)


@pytest.mark.parametrize("profile", [None, "live"])
def test_profile_mismatch_refuses_every_command(tmp_path, profile):
    mod, _, cmds = fake_linuxcnc(write_ini(tmp_path, profile))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    b.poll()
    _assert_refused(b, tmp_path, cmds)


def test_link_loss_refuses_every_command(tmp_path):
    mod, st, cmds = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    b.poll()
    st.fail = True
    b.poll()
    st.fail = False
    _assert_refused(b, tmp_path, cmds)


def test_live_mode_refuses_sim_profile(tmp_path):
    mod, _, cmds = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.LIVE, linuxcnc_module=mod)
    assert not b.poll().connected
    _assert_refused(b, tmp_path, cmds)


def test_uncaught_poll_failure_revokes_both_backends(mock, clock, tmp_path):
    ready(mock, clock)
    mod, _, cmds = fake_linuxcnc(write_ini(tmp_path, "sim"))
    adapter = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert adapter.poll().connected
    for backend in (mock, adapter):
        missing = backend.poll_failed("unexpected poll failure")
        assert not missing.connected and missing.fault_reason == "unexpected poll failure"
        _assert_refused(backend, tmp_path, cmds)
        assert not backend.poll().connected
        _assert_refused(backend, tmp_path, cmds)
