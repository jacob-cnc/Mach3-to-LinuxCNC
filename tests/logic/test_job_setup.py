"""The LIVE Start rule: only an applied dry run with clear readiness."""

from types import SimpleNamespace

from gui.job_setup import JobSetup
from machine.interface import OperatingMode
from tests.logic.test_dry_run import FakeBackend

PROGRAM = "G20 G90\nG54\nT4 M6\nG43 H4\nM2\n"


class LiveFake(FakeBackend):
    mode = OperatingMode.LIVE

    def add_log_listener(self, fn):
        self.listeners.append(fn)

    def snap(self):
        from dataclasses import replace
        from machine.interface import ToolEntry
        return replace(super().snap(), mode=self.mode, tools=(ToolEntry(4, 1.3),))


def make():
    b = LiveFake()
    gate = SimpleNamespace(loaded=SimpleNamespace(load=1, digest="d", text=PROGRAM))
    job = JobSetup(b, gate, folder="")
    job.observe(b.snap())
    return b, job


def test_live_needs_an_applied_dry_run_and_clear_setup():
    b, job = make()
    assert "not released" in job.start_block_reason(b.snap())
    assert job.arm_dry_run(1.0) == ""
    job.observe(b.snap())
    why = job.start_block_reason(b.snap())
    assert why.startswith("setup:")                  # nothing recorded or confirmed
    for key in ("T4", "G54.X", "G54.Y", "G54.Z"):
        assert job.confirm(key) == ""
    assert job.start_block_reason(b.snap()) == ""
    # HAL drops the inhibit: no longer applied.
    b.inhibit = False
    assert "not applied" in job.start_block_reason(b.snap())


def test_confirmation_voided_by_reload():
    b, job = make()
    job.confirm("T4")
    job.gate.loaded = SimpleNamespace(load=2, digest="d", text=PROGRAM)
    job.observe(b.snap())
    assert not job.confirmed


def test_sim_without_dry_run_keeps_its_gate():
    b, job = make()
    b.mode = OperatingMode.SIM
    assert job.start_block_reason(b.snap()) == ""
