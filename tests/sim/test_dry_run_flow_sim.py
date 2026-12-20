"""The whole dry-run flow against LinuxCNC (SIM profile): load through the
gate, confirm setup, arm (lifted G54 Z + HAL inhibit), interpreter Check on
the lifted setup, Start, program end, offsets restored. Runs only where
LinuxCNC is installed (tools/run_sim_tests.sh), never in CI."""

from __future__ import annotations

from gui.job_setup import JobSetup
from gui.program_gate import ProgramGate
from machine.cycle import ProgramState
from tests.sim.test_sim_integration import (  # noqa: F401 - fixtures
    backend, ensure_demo_datum, gets, ok, poll_for, press, sim,
)

# CAM style: work Z0 on the part, clearance Z0.25, M3 (held off by the inhibit).
PROGRAM = (b"G17 G90 G94 G40 G49 G80\nG20\nG54\nG0 Z0.25\nG0 X0.5 Y0.5\nM3 S8000\n"
           b"G1 Z-0.05 F20\nG1 X1.0 F30\nG0 Z0.25\nM5\nM2\n")


def tick(b, job, gate, seconds, until=None):
    def step(s):
        gate.poll(s)
        job.observe(s)
        return until is not None and until(s)
    return poll_for(b, seconds, step)


def check(b, job, gate):
    s = tick(b, job, gate, 0.3)
    why = gate.begin_check(s)
    if "settling" in why:                       # the operator presses Check again
        s = tick(b, job, gate, job.dry_run.SETTLE_S + 0.2)
        why = gate.begin_check(s)
    assert why == "", why
    tick(b, job, gate, 25, lambda s: gate.outcome is not None)
    return gate.outcome


def test_dry_run_flow_in_sim(backend, tmp_path):
    b = backend
    ensure_demo_datum(b)                       # G54 Z0 at machine Z-1
    gate = ProgramGate(b)
    job = JobSetup(b, gate, folder=str(tmp_path))
    gate.setup_start_reason = job.start_block_reason
    gate.setup_check_reason = job.check_block_reason
    ok(gate.load(PROGRAM, "dry-run-flow.ngc"))
    s = tick(b, job, gate, 0.5)
    assert [r.label for r in job.readiness.rows] == ["G54 X", "G54 Y", "G54 Z"]
    for row in job.readiness.rows:
        assert job.confirm(row.key) == ""
    z0 = s.offsets.wcs[0][2]

    # 1.000 in lift: the clearance moves would reach machine Z+0.25. The
    # Check on the lifted setup must say so before anything moves.
    assert job.arm_dry_run(1.0) == ""
    s = tick(b, job, gate, 3, lambda s: job.dry_run.applied(s))
    assert job.dry_run.applied(s), s.dry_run
    out = check(b, job, gate)
    assert not out.passed and "Beyond travel" in out.summary(), out.summary()
    assert job.end_dry_run() == ""
    s = tick(b, job, gate, 3, lambda s: not job.dry_run.armed)
    assert not job.dry_run.armed and abs(s.offsets.wcs[0][2] - z0) < 1e-6

    # 0.5 in lift fits: Check passes, Start is allowed, the run ends, the
    # originals come back and readiness still holds (restore is not a change).
    assert job.arm_dry_run(0.5) == ""
    s = tick(b, job, gate, 3, lambda s: job.dry_run.applied(s))
    assert abs(s.offsets.wcs[0][2] - (z0 + 0.5)) < 1e-6
    out = check(b, job, gate)
    assert out.passed, out.summary()
    s = tick(b, job, gate, 0.3)
    why = gate.start_block_reason(s)
    assert why == "", why
    press("cycle-start", b)
    s = tick(b, job, gate, 0.5)
    ok(b.run_program(s.pending_start_request))
    gate.note_started()
    seen = []
    tick(b, job, gate, 3, lambda s: s.program_state is ProgramState.RUNNING)

    def done(s):
        if s.program_state is ProgramState.RUNNING and s.spindle_dir == 1:
            seen.append(gets("spindle-run-enable"))
        return s.program_state is ProgramState.IDLE and not job.dry_run.armed
    s = tick(b, job, gate, 40, done)
    assert seen and set(seen) == {"FALSE"}, seen
    assert not job.dry_run.armed, (job.dry_run.message, s.offsets.wcs[0])
    assert abs(s.offsets.wcs[0][2] - z0) < 1e-6
    assert not s.dry_run.active
    assert job.readiness.ok, job.readiness.block_reason()
    assert not (tmp_path / "mill-dry-run-restore.json").exists()
