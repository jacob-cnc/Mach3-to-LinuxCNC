"""Offline rehearsal of the dry-run flow through the real window (mock machine):
load, set up, arm, Start from the panel, Abort, offsets restored."""

from machine.cycle import ProgramState
from tests.gui.test_main_window import EXAMPLE, make_ready, step, win  # noqa: F401


def test_dry_run_flow(win, clock):
    b, job = win.backend, win.job
    make_ready(win, clock)
    assert b.mdi("G0 X2 Y2 Z-2.5").ok
    step(win, clock, 8.0)
    assert win.edit.open_file(EXAMPLE) and win.edit.load_to_controller().ok
    step(win, clock, 0.1)
    assert [r.label for r in job.readiness.rows] == ["G54 X", "G54 Y", "G54 Z"]
    assert not job.readiness.ok

    # Touch-off is recorded; arming needs it no more than LIVE Start does,
    # but the Start rule (applied while armed, in every mode) does.
    for axis in range(3):
        assert b.touch_off(axis, 0.0).ok
        step(win, clock, 0.1)
    assert job.readiness.ok, job.readiness.block_reason()
    z0 = b.snapshot.offsets.wcs[0][2]

    assert job.arm_dry_run(1.0) == ""
    step(win, clock, 0.2)
    s = b.snapshot
    assert job.dry_run.applied(s) and s.dry_run.spindle_inhibited
    assert abs(s.offsets.wcs[0][2] - (z0 + 1.0)) < 1e-6
    assert job.readiness.ok                         # judged at the real value
    assert win.dry_run_band.isVisibleTo(win) and "DRY RUN +1.000" in win.dry_run_band.text()

    b.panel_buttons(start=True)
    step(win, clock, 0.1)
    b.panel_buttons(start=False)
    step(win, clock, 0.5)
    assert b.snapshot.program_state is ProgramState.RUNNING, win.run.lbl_start_gate.text()

    assert b.abort().ok
    step(win, clock, 0.5)
    s = b.snapshot
    assert abs(s.offsets.wcs[0][2] - z0) < 1e-6
    assert not job.dry_run.armed and not s.dry_run.active
    assert not win.dry_run_band.isVisibleTo(win)
    assert job.readiness.ok                         # the restore is not "changed"
