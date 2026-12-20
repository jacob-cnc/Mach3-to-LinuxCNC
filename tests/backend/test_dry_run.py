"""Dry-run spindle inhibit: backend rules and the HAL wiring they rely on.

The HAL latch itself is exercised in LinuxCNC by tests/sim/test_dry_run_sim.py.
"""

import re
from pathlib import Path

import pytest

from machine.cycle import ProgramState
from machine.dry_run_hal import LATCH_GRACE_S
from machine.interface import CommandStatus, OperatingMode, PowerState
from machine.live_backend import LiveBackend
from tests.backend.test_live_backend import FakeComp, fake_linuxcnc, write_ini
from tests.conftest import ready, run

ROOT = Path(__file__).resolve().parents[2]


# ---- mock ----------------------------------------------------------------

def test_mock_arms_only_with_machine_on_and_idle(mock, clock):
    assert mock.poll().dry_run.available
    r = mock.set_dry_run(True)
    assert r.status is CommandStatus.REJECTED and "not on" in r.reason
    ready(mock, clock)
    assert mock.set_dry_run(True).ok
    s = run(mock, clock, 0.05)
    assert s.dry_run.active and s.dry_run.spindle_inhibited
    assert mock.set_dry_run(False).ok
    assert not run(mock, clock, 0.05).dry_run.active


@pytest.mark.parametrize("stop", ["estop", "machine_off"])
def test_mock_estop_and_machine_off_drop_it_for_good(mock, clock, stop):
    ready(mock, clock)
    assert mock.set_dry_run(True).ok
    assert getattr(mock, stop)().ok
    assert not run(mock, clock, 0.05).dry_run.active
    if stop == "estop":
        assert mock.estop_reset().ok
    assert mock.machine_on().ok
    s = run(mock, clock, 0.1)
    assert s.power is PowerState.ON and not s.dry_run.active      # never re-arms


def test_mock_holds_spindle_output_off(mock, clock):
    ready(mock, clock)
    assert mock.spindle(1, 8000).ok
    assert run(mock, clock, 0.05).diagnostics["O00"].commanded is True
    assert mock.set_dry_run(True).ok
    o00 = run(mock, clock, 0.05).diagnostics["O00"]
    assert o00.commanded is False and "inhibited" in o00.units


# ---- live backend against a fake HAL component ---------------------------

def live(tmp_path, *, power_on=True):
    mod, st, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    st.task_state = 4 if power_on else 3
    now = [100.0]
    b = LiveBackend(OperatingMode.SIM, linuxcnc_module=mod, clock=lambda: now[0])
    comp = FakeComp({"dry-run-request": False, "dry-run-active": False,
                     "dry-run-spindle-inhibited": False})
    b._comp, b._bound = comp, set(comp)
    return b, comp, now


def hal_latches(comp):
    comp["dry-run-active"] = comp["dry-run-spindle-inhibited"] = comp["dry-run-request"]


def test_live_arm_writes_request_and_reads_hal_back(tmp_path):
    b, comp, _ = live(tmp_path)
    s = b.poll()
    assert s.dry_run.available and not s.dry_run.active
    assert b.set_dry_run(True).ok and comp["dry-run-request"] is True
    assert not b.poll().dry_run.active             # GUI intent alone never counts
    hal_latches(comp)
    s = b.poll()
    assert s.dry_run.active and s.dry_run.spindle_inhibited
    assert b.set_dry_run(False).ok and comp["dry-run-request"] is False


def test_live_releases_a_request_hal_dropped(tmp_path):
    b, comp, now = live(tmp_path)
    b.poll()
    assert b.set_dry_run(True).ok
    hal_latches(comp)
    b.poll()
    comp["dry-run-active"] = comp["dry-run-spindle-inhibited"] = False    # E-stop in HAL
    b.poll()
    assert comp["dry-run-request"] is False        # next arm is a fresh edge


def test_live_unlatched_request_is_released_after_grace(tmp_path):
    b, comp, now = live(tmp_path)
    b.poll()
    assert b.set_dry_run(True).ok
    b.poll()
    assert comp["dry-run-request"] is True         # within the grace period
    now[0] += LATCH_GRACE_S + 0.01
    b.poll()
    assert comp["dry-run-request"] is False


def test_live_arm_refused_off_or_running_and_unwired(tmp_path):
    b, comp, _ = live(tmp_path, power_on=False)
    b.poll()
    assert "not on" in b.set_dry_run(True).reason and comp["dry-run-request"] is False
    b, comp, _ = live(tmp_path)
    b._stat.task_mode, b._stat.interp_state = 2, 2           # AUTO, reading
    assert b.poll().program_state is ProgramState.RUNNING
    assert "arm dry run while idle" in b.set_dry_run(True).reason
    assert b.set_dry_run(False).ok                           # disarm always
    b, comp, _ = live(tmp_path)
    b._bound = set()
    assert not b.poll().dry_run.available
    assert "not wired" in b.set_dry_run(True).reason


def test_live_close_drops_the_request_before_removing_the_pin(tmp_path):
    b, comp, _ = live(tmp_path)
    b.poll()
    assert b.set_dry_run(True).ok
    b.close()
    assert comp["dry-run-request"] is False


# ---- HAL text: the inhibit can only force outputs off ---------------------

@pytest.mark.parametrize("hal", ["config/live/hm2-7i95t.hal", "config/sim/industry-mill-sim.hal"])
def test_hal_gates_spindle_output_with_the_latch(hal):
    text = (ROOT / hal).read_text(encoding="utf8")
    inactive = re.search(r"^net dry-run-inactive dry-run-latch\.fault-out => (.*)$", text, re.M)
    assert inactive and "spindle-run.in-" in inactive.group(1)
    assert re.search(r"^net dry-run-request => dry-run-ok\.in-00 dry-run-latch\.reset$", text, re.M)
    assert re.search(r"^net dry-run-machine-on motion\.motion-enabled => dry-run-ok\.in-02$",
                     text, re.M)
    if "live" in hal:
        # The M3 trip is suppressed only through the same permissive.
        assert "spindle-allowed.in-02" in inactive.group(1)
