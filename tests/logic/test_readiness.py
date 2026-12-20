"""Setup ledger and readiness: the safety-relevant rules only."""

from dataclasses import replace

from machine.interface import (CommandResult, CommandStatus, Freshness, MachineSnapshot,
                               OffsetTable, OperatingMode, ToolEntry, WCS_NAMES)
from machine.readiness import State, evaluate, requirements
from machine.setup_ledger import SETTLE_S, SetupLedger

CAM = """; CAM_TOOL_V1 T9 UNIT=inch KIND=flat DIA=0.25 SRC=explicit
; T7 listed in a header comment
(T8 M6 inside a comment)
G20 G90
G54
G53 G0 Z0
(MSG, Load T4: spot drill)
T4 M6
G43 H4
G55
T2
M6
G43 H2
M2
"""


def snap(tools=((4, 1.3), (2, 1.8)), wcs=None, g92=(0.0, 0.0, 0.0), active="G54", seq=1):
    rows = [(0.0, 0.0, 0.0)] * len(WCS_NAMES)
    for name, v in (wcs or {}).items():
        rows[WCS_NAMES.index(name)] = v
    return MachineSnapshot(
        mode=OperatingMode.OFFLINE, sequence=seq, connected=True, freshness=Freshness.FRESH,
        tools=tuple(ToolEntry(n, z) for n, z in tools), active_wcs=active,
        offsets=OffsetTable(wcs=tuple(rows), g92=g92))


def ok(cmd):
    return CommandResult("r1", cmd, CommandStatus.ACCEPTED)


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def test_requirements_come_from_executable_words_only():
    r = requirements(CAM)
    assert list(r.tools) == [2, 4]            # not T7, T8 or T9
    assert r.tools[4] == 8 and r.tools[2] == 11
    assert list(r.wcs) == ["G54", "G55"]
    assert list(requirements("G59.1\nM61 Q3\n").tools) == [3]
    assert list(requirements("G59.1\n").wcs) == ["G59.1"]


def test_unrecorded_blocks_until_set_or_confirmed():
    s = snap()
    ledger = SetupLedger()
    ready = evaluate(requirements(CAM), s, ledger)
    assert not ready.ok
    assert {r.state for r in ready.rows} == {State.NOT_RECORDED}
    confirmed = {r.key: r.value for r in ready.rows}
    assert evaluate(requirements(CAM), s, ledger, confirmed).ok
    # A confirmation is tied to the value it saw.
    moved = snap(wcs={"G55": (0.0, 0.0, -1.0)})
    again = evaluate(requirements(CAM), moved, ledger, confirmed)
    assert [r.label for r in again.rows if r.blocking] == ["G55 Z"]


def test_missing_tool_cannot_be_confirmed():
    s = snap(tools=((4, 1.3),))
    ready = evaluate(requirements(CAM), s, SetupLedger(), {"T2": 1.8})
    row = next(r for r in ready.rows if r.key == "T2")
    assert row.state is State.MISSING and not ready.ok


def test_touch_off_is_recorded_and_outside_change_is_flagged(tmp_path):
    clock = Clock()
    path = str(tmp_path / "setup.json")
    ledger = SetupLedger(path, clock=clock)
    ledger.observe(snap(seq=1))
    ledger.on_command(ok("touch_off"), "G10 L20 P0 Z0.000000")      # live spelling
    ledger.observe(snap(seq=2))                                      # not applied yet
    assert ledger.pending("G54.Z")
    ledger.observe(snap(wcs={"G54": (0.0, 0.0, -2.1)}, seq=3))
    assert ledger.get("G54.Z").value == -2.1 and ledger.get("G54.X") is None
    # Zero is a valid recorded value: same value after the settle time.
    ledger.on_command(ok("set_work_offset"), "G55 X0.0000 Y0.0000 Z0.0000")   # mock spelling
    clock.t += SETTLE_S
    ledger.observe(snap(wcs={"G54": (0.0, 0.0, -2.1)}, seq=4))
    assert ledger.get("G55.X").value == 0.0
    # Survives a restart; a value changed while closed shows as changed.
    reloaded = SetupLedger(path, clock=clock)
    later = snap(wcs={"G54": (0.0, 0.0, -2.0)})
    row = next(r for r in evaluate(requirements("G54\n"), later, reloaded).rows
               if r.key == "G54.Z")
    assert row.state is State.CHANGED and row.blocking


def test_rejected_command_records_nothing():
    ledger = SetupLedger()
    ledger.observe(snap())
    ledger.on_command(CommandResult("r", "set_tool", CommandStatus.REJECTED, "busy"),
                      "T4 Z1.3000 D0.2500")
    assert not ledger.pending("T4")


def test_tool_entry_recorded_from_live_spelling():
    clock = Clock()
    ledger = SetupLedger(clock=clock)
    ledger.observe(snap())
    ledger.on_command(ok("set_tool"), "T4 Z1.3500 D0.2500")
    ledger.observe(snap(tools=((4, 1.35), (2, 1.8)), seq=2))
    assert ledger.get("T4").value == 1.35


def test_g92_blocks():
    s = replace(snap(), offsets=replace(snap().offsets, g92=(0.0, 0.0, 0.5)))
    confirmed = {r.key: r.value for r in evaluate(requirements(CAM), s, SetupLedger()).rows}
    ready = evaluate(requirements(CAM), s, SetupLedger(), confirmed)
    assert not ready.ok and "G92" in ready.block_reason()


def test_corrupt_records_fail_closed(tmp_path):
    p = tmp_path / "setup.json"
    p.write_text("{not json")
    ledger = SetupLedger(str(p))
    assert ledger.load_error and not ledger.records
