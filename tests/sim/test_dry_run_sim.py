"""Dry-run spindle inhibit against LinuxCNC running the SIM profile.

Checks the HAL latch in config/sim/industry-mill-sim.hal (the same nets as
config/live/hm2-7i95t.hal, machine/dry_run_hal.py) through LiveBackend:
arm only with the machine on, read back applied, spindle output held off
while M3 is commanded, dropped by E-stop and machine off and never re-armed
by itself, unchanged by program end. Runs only where LinuxCNC is installed
(tools/run_sim_tests.sh), never in CI.
"""

from __future__ import annotations

from machine.cycle import ProgramState
from machine.interface import CommandStatus, PowerState
from tests.sim.test_sim_integration import (  # noqa: F401 - fixtures
    backend, ensure_demo_datum, ensure_on_and_homed, gets, ok, poll_for, run_file, sim,
)


def applied(s) -> bool:
    return s.dry_run.active and s.dry_run.spindle_inhibited


def arm(b):
    ok(b.set_dry_run(True))
    return poll_for(b, 1, applied)


def test_dr01_wired_and_off_at_start(backend):
    s = poll_for(backend, 0.3)
    assert s.dry_run.available
    assert not s.dry_run.active and not s.dry_run.spindle_inhibited
    assert gets("dry-run-active") == "FALSE"


def test_dr02_arm_refused_unless_machine_on(backend):
    if backend.poll().power is PowerState.ON:
        ok(backend.machine_off())
        poll_for(backend, 1, lambda s: s.power is not PowerState.ON)
    r = backend.set_dry_run(True)
    assert r.status is CommandStatus.REJECTED and "not on" in r.reason
    assert gets("dry-run-request") == "FALSE"


def test_dr03_inhibit_holds_spindle_output_off(backend):
    ensure_on_and_homed(backend)
    ok(backend.spindle(1, 1200))
    poll_for(backend, 3, lambda s: s.spindle_dir == 1)
    assert gets("spindle-run-enable") == "TRUE"
    s = arm(backend)
    assert applied(s)
    assert gets("spindle-on") == "TRUE" and gets("spindle-run-enable") == "FALSE"
    ok(backend.set_dry_run(False))
    s = poll_for(backend, 1, lambda s: not s.dry_run.active)
    assert not s.dry_run.spindle_inhibited
    assert gets("spindle-run-enable") == "TRUE"
    ok(backend.spindle(0, 0))
    poll_for(backend, 3, lambda s: s.spindle_dir == 0)


def test_dr04_estop_drops_it_and_it_never_rearms_itself(backend):
    ensure_on_and_homed(backend)
    arm(backend)
    ok(backend.estop())
    s = poll_for(backend, 1, lambda s: not s.dry_run.active)
    assert not s.dry_run.active
    ok(backend.estop_reset())
    ok(backend.machine_on())
    s = poll_for(backend, 1.0, lambda s: s.power is PowerState.ON)
    s = poll_for(backend, 0.5)
    assert s.power is PowerState.ON and not s.dry_run.active
    # The stale request was released, so a new arm is an edge and latches.
    assert gets("dry-run-request") == "FALSE"
    assert applied(arm(backend))
    ok(backend.set_dry_run(False))


def test_dr05_machine_off_drops_it(backend):
    ensure_on_and_homed(backend)
    arm(backend)
    ok(backend.machine_off())
    s = poll_for(backend, 1, lambda s: not s.dry_run.active)
    assert not s.dry_run.active and gets("spindle-run-enable") == "FALSE"
    ok(backend.machine_on())
    s = poll_for(backend, 0.5)
    assert not s.dry_run.active


def test_dr06_program_with_m3_runs_spindle_off_and_stays_armed(backend, tmp_path):
    ensure_demo_datum(backend)
    arm(backend)
    program = ("G20 G90 G54\nG0 Z0.25\nG0 X0.5 Y0.5\nM3 S8000\nG1 Z0.1 F20\n"
               "G1 X1.0 F30\nG0 Z0.25\nM5\nM2\n")
    seen = []

    original_poll = backend.poll

    def watching():
        s = original_poll()
        if s.program_state is ProgramState.RUNNING and s.spindle_dir == 1:
            seen.append(gets("spindle-run-enable"))
        return s
    backend.poll = watching
    try:
        s = run_file(backend, tmp_path, "dry-run-m3.ngc", program)
    finally:
        backend.poll = original_poll
    assert seen and set(seen) == {"FALSE"}, seen
    # HAL does not end the dry run at program end; machine/dry_run.py does.
    assert applied(s)
    ok(backend.set_dry_run(False))
    assert not poll_for(backend, 1, lambda s: not s.dry_run.active).dry_run.active
