"""Dry-run lift and restore: the safety-relevant transitions only."""

from machine.cycle import ProgramState
from machine.dry_run import DryRun
from machine.interface import (AxisState, CommandResult, CommandStatus, DryRunState,
                               Freshness, MachineSnapshot, OffsetTable, OperatingMode,
                               PowerState, WCS_NAMES)
from machine.readiness import evaluate, requirements
from machine.setup_ledger import SetupLedger


class FakeBackend:
    """Just enough backend: offsets and the HAL inhibit, read back in snapshots."""

    def __init__(self):
        self.wcs = [[0.0, 0.0, 0.0] for _ in WCS_NAMES]
        self.wcs[0][2] = -2.0
        self.inhibit = False
        self.refuse_offsets = False
        self.power = PowerState.ON
        self.state = ProgramState.IDLE
        self.listeners = []
        self.writes = []

    def _result(self, cmd, ok, args=""):
        r = CommandResult("x", cmd, CommandStatus.ACCEPTED if ok else CommandStatus.REJECTED,
                          "" if ok else "refused")
        for fn in self.listeners:
            fn(r, args)
        return r

    def set_dry_run(self, on):
        self.inhibit = on
        return self._result("set_dry_run", True)

    def set_work_offset(self, name, values):
        if self.refuse_offsets:
            return self._result("set_work_offset", False)
        for a, v in values.items():
            self.wcs[WCS_NAMES.index(name)][a] = v
        self.writes.append((name, values))
        return self._result("set_work_offset", True, name + " Z0")

    def snap(self):
        return MachineSnapshot(
            mode=OperatingMode.SIM, connected=True, freshness=Freshness.FRESH,
            power=self.power, program_state=self.state,
            axes=(AxisState(homed=True),) * 3,
            offsets=OffsetTable(wcs=tuple(tuple(r) for r in self.wcs)),
            dry_run=DryRunState(True, self.inhibit and self.power is PowerState.ON,
                                self.inhibit and self.power is PowerState.ON))


def test_arm_lifts_restores_and_ledger_ignores_it(tmp_path):
    b = FakeBackend()
    ledger = SetupLedger()
    b.listeners.append(ledger.on_command)
    d = DryRun(b, str(tmp_path / "dryrun.json"), ledger)
    ledger.observe(b.snap())
    assert d.arm(b.snap(), ["G54"], 1.0) == ""
    assert (tmp_path / "dryrun.json").exists()
    s = b.snap()
    assert d.applied(s) and abs(b.wcs[0][2] - (-1.0)) < 1e-9
    assert not ledger.pending("G54.Z")                  # the lift is not setup
    # Readiness judges the real (un-lifted) value.
    row = next(r for r in evaluate(requirements("G54\n"), s, ledger, {"G54.Z": -2.0},
                                   d.shift()).rows if r.key == "G54.Z")
    assert not row.blocking
    # A run starts and ends: originals come back, record goes.
    b.state = ProgramState.RUNNING
    d.observe(b.snap())
    b.state = ProgramState.IDLE
    d.observe(b.snap())
    assert b.wcs[0][2] == -2.0 and not b.inhibit
    d.observe(b.snap())
    assert not d.armed and not (tmp_path / "dryrun.json").exists()


def test_estop_mid_run_restores_once_power_is_back():
    b = FakeBackend()
    d = DryRun(b)
    d.arm(b.snap(), ["G54"], 0.5)
    b.state = ProgramState.RUNNING
    d.observe(b.snap())
    b.power, b.state = PowerState.ESTOP, ProgramState.IDLE
    d.observe(b.snap())
    assert d.restoring and b.wcs[0][2] == -1.5          # not restored while in E-stop
    assert "STILL LIFTED" in d.band(b.snap()) and d.block_reason()
    b.power = PowerState.ON
    d.observe(b.snap())
    d.observe(b.snap())
    assert b.wcs[0][2] == -2.0 and not d.armed


def test_crash_leaves_a_record_that_blocks_until_restored(tmp_path):
    path = str(tmp_path / "dryrun.json")
    b = FakeBackend()
    DryRun(b, path).arm(b.snap(), ["G54"], 1.0)         # GUI dies here
    again = DryRun(b, path)
    assert again.armed and again.block_reason() and not again.applied(b.snap())
    again.observe(b.snap())
    again.observe(b.snap())
    assert b.wcs[0][2] == -2.0 and not again.armed


def test_unreadable_record_fails_closed(tmp_path):
    p = tmp_path / "dryrun.json"
    p.write_text("garbage")
    d = DryRun(FakeBackend(), str(p))
    assert d.armed and d.unknown and d.block_reason()
    d.discard_unknown()
    assert not d.armed


def test_refused_lift_rolls_back():
    b = FakeBackend()
    b.refuse_offsets = True
    d = DryRun(b)
    assert d.arm(b.snap(), ["G54"], 1.0)
    assert not b.inhibit and d.restoring


def test_arm_refusals():
    b = FakeBackend()
    d = DryRun(b)
    assert "lift" in d.arm_block_reason(b.snap(), ["G54"], 5.0)
    b.state = ProgramState.RUNNING
    assert d.arm_block_reason(b.snap(), ["G54"], 1.0) == "program active"


def test_inhibit_dropped_only_after_spindle_command_stops():
    from dataclasses import replace
    b = FakeBackend()
    d = DryRun(b)
    d.arm(b.snap(), ["G54"], 1.0)
    d.observe(replace(b.snap(), spindle_dir=1))          # M3 still commanded
    d.end()                                             # offsets written back
    assert b.inhibit
    d.observe(replace(b.snap(), spindle_dir=1))
    assert d.armed and b.inhibit
    d.observe(b.snap())
    assert not d.armed and not b.inhibit
