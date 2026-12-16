"""LiveBackend against a fake linuxcnc module: fail-closed behavior only.

These prove the safety rules of the prepared interface, not LinuxCNC
compatibility. That needs the P4 LinuxCNC simulation profile.
"""

import types

import pytest

from machine.factory import create_backend
from machine.interface import CommandStatus, Freshness, OperatingMode
from machine.live_backend import LiveBackend, hal_pin_name


class FakeStat:
    def __init__(self, ini):
        self.ini_filename = ini
        self.fail = False
        self.task_state = 1
        self.task_mode = 1
        self.interp_state = 1
        self.queue = 0
        self.inpos = True
        self.paused = False
        self.g5x_offset = (0.0,) * 9
        self.g92_offset = (0.0,) * 9
        self.tool_offset = (0.0,) * 9
        self.actual_position = (1.0, 2.0, -0.5) + (0.0,) * 6
        self.homed = (1, 1, 1)
        self.gcodes = (200,)
        self.file = ""
        self.motion_line = 0
        self.current_vel = 0.0
        self.spindle = [{"speed": 0.0}]
        self.tool_in_spindle = 0
        self.flood = 0
        self.mist = 0
        self.feedrate = 1.0
        self.rapidrate = 1.0

    def poll(self):
        if self.fail:
            raise RuntimeError("emcStatusBuffer invalid")


def fake_linuxcnc(ini):
    st = FakeStat(ini)
    cmds = []
    mod = types.SimpleNamespace(
        STATE_ESTOP=1, STATE_ESTOP_RESET=2, STATE_OFF=3, STATE_ON=4,
        MODE_MANUAL=1, MODE_AUTO=2, MODE_MDI=3,
        INTERP_IDLE=1, INTERP_PAUSED=3,
        stat=lambda: st,
        command=lambda: types.SimpleNamespace(
            state=lambda s: cmds.append(("state", s)),
            mode=lambda m: cmds.append(("mode", m)),
            mdi=lambda c: cmds.append(("mdi", c)),
            wait_complete=lambda t: 0),
        error_channel=lambda: types.SimpleNamespace(poll=lambda: None),
    )
    return mod, st, cmds


def write_ini(tmp_path, profile):
    p = tmp_path / "m.ini"
    body = "[EMC]\nMACHINE=test\n"
    if profile:
        body += f"[MILL_GUI]\nPROFILE = {profile}\n"
    p.write_text(body)
    return str(p)


def test_offline_mode_never_builds_live():
    with pytest.raises(ValueError):
        LiveBackend(OperatingMode.OFFLINE)


def test_without_linuxcnc_sim_is_disconnected_not_mock():
    b = create_backend("sim")
    s = b.poll()
    assert type(b).__name__ == "LiveBackend"
    assert not s.connected and s.freshness is Freshness.MISSING
    r = b.machine_on()
    assert r.status is CommandStatus.REJECTED and r.reason == "not connected"


@pytest.mark.parametrize("profile", [None, "live"])
def test_sim_refuses_wrong_or_missing_profile(tmp_path, profile):
    mod, _, cmds = fake_linuxcnc(write_ini(tmp_path, profile))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert not b.poll().connected
    assert "refusing" in b.connect_error
    assert b.mdi("G0 X1").status is CommandStatus.REJECTED
    assert cmds == []


def test_sim_attaches_with_sim_profile_but_blocks_without_status(tmp_path):
    mod, _, cmds = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    s = b.poll()
    assert s.connected and s.freshness is Freshness.FRESH
    assert s.axes[0].machine_in == 1.0
    # No HAL component -> mandatory status missing -> motion refused.
    r = b.mdi("G0 X1")
    assert r.status is CommandStatus.REJECTED and "I09 missing" in r.reason
    assert cmds == []


def test_connection_loss_locks_commands_without_retry(tmp_path):
    mod, st, cmds = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    b.poll()
    st.fail = True
    s = b.poll()
    assert not s.connected and "connection lost" in s.fault_reason
    st.fail = False
    assert not b.poll().connected          # no silent reattach
    assert b.estop_reset().status is CommandStatus.REJECTED
    assert cmds == []


def test_hal_pin_names_are_logical():
    assert hal_pin_name("I09") == "estop-ok"        # register signal name
    assert hal_pin_name("P00") == "mpg-x"


def test_estop_reset_refused_without_healthy_estop_chain(tmp_path):
    mod, _, cmds = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    b.poll()
    r = b.estop_reset()
    assert r.status is CommandStatus.REJECTED and r.reason == "I09 missing"
    assert cmds == []


def test_close_removes_component_and_locks(tmp_path):
    mod, _, cmds = fake_linuxcnc(write_ini(tmp_path, "sim"))
    exited = []
    comp = types.SimpleNamespace(exit=lambda: exited.append(True))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    b._comp = comp
    b.close()
    assert exited == [True]
    assert not b.poll().connected
    assert b.mdi("G0 X1").status is CommandStatus.REJECTED
    b.close()                                   # idempotent


class FakeComp(dict):
    def exit(self):
        pass


def test_tool_change_handshake_is_four_phase(tmp_path):
    mod, st, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    comp = FakeComp({"tool-change-request": False, "tool-change-number": 0,
                     "tool-changed": False, "tool-change-acked": False,
                     "estop-ok": True, "estop-ok-valid": True,
                     "vfd-fault": False, "vfd-fault-valid": True})
    b._comp = comp
    b._bound = set(comp)
    assert b.poll().tool_change_request is None
    comp["tool-change-request"], comp["tool-change-number"] = True, 3
    s = b.poll()
    assert s.tool_change_request == 3
    assert b.confirm_tool_change(4).status is CommandStatus.REJECTED   # not the prompt
    assert b.confirm_tool_change(3).ok
    assert comp["tool-changed"] is True
    assert b.poll().tool_change_request is None        # confirmed, HAL not latched yet
    comp["tool-change-acked"] = True                   # HAL latched the rising edge
    b.poll()
    assert comp["tool-changed"] is False               # GUI releases at once (a pulse)
    assert b.poll().tool_change_request is None        # latched: no second prompt
    # A new request before iocontrol even dropped the old one is never
    # acknowledged by a level left high: the GUI output is already low.
    comp["tool-change-request"], comp["tool-change-acked"] = False, False
    b.poll()
    comp["tool-change-request"], comp["tool-change-number"] = True, 5
    assert b.poll().tool_change_request == 5 and comp["tool-changed"] is False


def test_tool_change_releases_when_request_drops_before_the_latch(tmp_path):
    mod, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    comp = FakeComp({"tool-change-request": True, "tool-change-number": 2,
                     "tool-changed": False, "tool-change-acked": False,
                     "estop-ok": True, "estop-ok-valid": True,
                     "vfd-fault": False, "vfd-fault-valid": True})
    b._comp = comp
    b._bound = set(comp)
    assert b.poll().tool_change_request == 2
    assert b.confirm_tool_change(2).ok
    comp["tool-change-request"] = False                # aborted meanwhile
    b.poll()
    assert comp["tool-changed"] is False


def test_tool_change_needs_every_handshake_pin(tmp_path):
    mod, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    comp = FakeComp({"tool-change-request": True, "tool-change-number": 2,
                     "tool-changed": False,
                     "estop-ok": True, "estop-ok-valid": True,
                     "vfd-fault": False, "vfd-fault-valid": True})
    b._comp = comp
    b._bound = set(comp)                               # no tool-change-acked
    assert b.poll().tool_change_request is None        # never prompts


def test_tool_change_needs_bound_pins(tmp_path):
    mod, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert b.poll().tool_change_request is None
    assert b.confirm_tool_change(1).status is CommandStatus.REJECTED


def test_hal_pins_reported_with_binding(tmp_path):
    mod, _, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    assert b.poll().hal_pins == ()
    b._comp = FakeComp({"estop-ok": True})
    b._bound = {"estop-ok"}
    pins = {p.name: p for p in b.poll().hal_pins}
    assert pins["estop-ok"].bound and pins["estop-ok"].value is True
    assert not pins["mpg-x"].bound and pins["mpg-x"].value is None


def test_spindle_entry_does_not_duplicate_the_loaded_tool(tmp_path):
    mod, st, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    T = types.SimpleNamespace
    # LinuxCNC 2.9 non-random changer: entry 0 is the spindle, a copy of T1.
    st.tool_table = (T(id=1, zoffset=1.1, diameter=0.25), T(id=1, zoffset=1.1, diameter=0.25),
                     T(id=2, zoffset=1.5, diameter=0.125), T(id=-1, zoffset=0.0, diameter=0.0))
    assert [t.number for t in b._tools(st)] == [1, 2]


@pytest.mark.parametrize("pin,reason", [
    ("estop-ok-valid", "I09 stale"), ("vfd-fault-valid", "I14 stale"),
    ("estop-ok", "I09 fault"), ("vfd-fault", "I14 fault"),
])
def test_machine_on_rechecks_inputs_between_polls(tmp_path, pin, reason):
    mod, st, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    st.task_state = mod.STATE_OFF
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    b._comp = {"estop-ok": True, "vfd-fault": False,
               "estop-ok-valid": True, "vfd-fault-valid": True}
    b._bound = set(b._comp)
    assert b.poll().connected
    b._comp[pin] = not b._comp[pin]
    assert b.machine_on().reason == reason
    assert not calls
    b.poll()
    b._comp[pin] = not b._comp[pin]
    assert b.machine_on().reason == reason
    assert not calls
    assert b.machine_off().ok
    b.poll()
    assert b.machine_on().ok
    assert calls == [("state", mod.STATE_OFF), ("state", mod.STATE_ON)]


@pytest.mark.parametrize("last_max", ["", "MAX_LIMIT=bad", "MAX_LIMIT=inf"])
def test_sim_missing_limits_refuses_before_dispatch(tmp_path, last_max):
    ini = write_ini(tmp_path, "sim")
    with open(ini, "a") as f:
        for axis in "XY":
            f.write(f"[AXIS_{axis}]\nMIN_LIMIT=0\nMAX_LIMIT=10\n")
        f.write(f"[AXIS_Z]\nMIN_LIMIT=-3\n{last_max}\n")
    mod, st, calls = fake_linuxcnc(ini)
    st.task_state = mod.STATE_ON
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    backend._comp = FakeComp({"estop-ok": True, "vfd-fault": False,
                              "estop-ok-valid": True, "vfd-fault-valid": True})
    backend._bound = set(backend._comp)
    backend.poll()
    result = backend.probe_cycle("z_down")
    assert not result.ok and "travel limits in SIM" in result.reason
    assert calls == [] and backend._probe_run is None


def test_compound_handback_is_not_blocked_by_stale_data(tmp_path):
    """SIM tester (R19): data going STALE ended the session in the GUI, but the
    handback was refused by the link check, leaving HAL routed and the X/Y
    wheels dead. The handback is local HAL writes, like abort."""
    from dataclasses import replace
    from machine.interface import Freshness
    from machine.live_backend import COMPOUND_NAMES
    mod, _st, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod)
    comp = FakeComp({n: 0 for n in COMPOUND_NAMES})
    comp.update({"compound-x-gain": 1.0, "compound-x-cancel": -1.0,
                 "compound-y-gain": 1.0, "compound-y-cancel": -1.0,
                 "compound-jog-inhibit": False})
    b._comp, b._bound = comp, set(comp)
    b.poll()
    b._snap = replace(b._snap, freshness=Freshness.STALE)
    b._last_ok = -1e9                                # make the snapshot read as stale
    assert b.set_compound_route((0, 1)).status is CommandStatus.REJECTED
    assert b.set_compound_route(()).ok
    assert comp["compound-x-gain"] == 0.0 and comp["compound-y-cancel"] == 0.0
    assert comp["compound-jog-inhibit"] is True      # released after COMPOUND_SETTLE_S
