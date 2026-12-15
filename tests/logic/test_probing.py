"""machine/probing.py: settings, start checks, call line, offset arithmetic."""

from dataclasses import replace

import pytest

from machine.cycle import ProgramState
from machine.interface import (
    AxisState, MachineSnapshot, OffsetTable, OperatingMode, PowerState, ProbeInput,
)
from machine.probing import (
    ProbeConfig, ProbeSettings, call_line, probe_block_reason, proposed_work_z,
    read_probe_config,
)

CFG = ProbeConfig(work_probe=True, tool_setter=True, work_probe_tool=99)


def snap(**kw):
    base = MachineSnapshot(
        mode=OperatingMode.SIM, connected=True, power=PowerState.ON,
        program_state=ProgramState.IDLE,
        axes=tuple(AxisState(machine_in=v, homed=True) for v in (3.0, 2.0, -0.5)),
        tool=99, offsets=OffsetTable(tool_length_in=2.5),
        probes={"I12": ProbeInput(present=True), "I13": ProbeInput(present=True)})
    return replace(base, **kw)


def why(s=None, mode=OperatingMode.SIM, cfg=CFG, settings=ProbeSettings(),
        z_limits=(-3.0, 0.0), kind="work"):
    return probe_block_reason(s or snap(), mode, cfg, settings, z_limits, kind)


def test_ready_snapshot_may_probe():
    assert why() == ""


@pytest.mark.parametrize("change, text", [
    (dict(connected=False), "no link"),
    (dict(power=PowerState.OFF), "not on"),
    (dict(program_state=ProgramState.RUNNING), "program"),
    (dict(tool_change_request=3), "tool change"),
    (dict(probe_busy=True), "running"),
    (dict(tool=1), "load the work probe (T99)"),
    (dict(offsets=OffsetTable(tool_length_in=0.0)), "G43"),
    (dict(probes={"I12": ProbeInput(present=True, active=True),
                  "I13": ProbeInput(present=True)}), "work probe (I12) already reads contact"),
    (dict(probes={"I12": ProbeInput(present=True),
                  "I13": ProbeInput(present=True, active=True)}), "tool setter (I13) already"),
    (dict(probes={"I12": ProbeInput(present=False)}), "no work probe"),
])
def test_each_condition_refuses(change, text):
    assert text in why(snap(**change))


def test_unhomed_and_moving_refuse():
    axes = snap().axes
    assert "home" in why(snap(axes=(replace(axes[0], homed=False),) + axes[1:]))
    assert "moving" in why(snap(axes=(replace(axes[0], moving=True),) + axes[1:]))


def test_live_tool_and_unknown_kinds_refuse():
    assert "not released" in why(mode=OperatingMode.LIVE)
    assert "not built" in why(kind="tool")
    assert "unknown" in why(kind="edge")
    assert "WORK_PROBE_TOOL" in why(cfg=replace(CFG, work_probe_tool=None))


def test_search_must_stay_inside_z_travel():
    assert "below Z travel" in why(snap(axes=snap().axes[:2] + (AxisState(-2.5, homed=True),)))
    assert why(z_limits=None) == ""


@pytest.mark.parametrize("bad", [
    dict(search_in=0.0), dict(search_in=float("nan")), dict(fast_in_min=100.0),
    dict(slow_in_min=20.0), dict(latch_in=0.5), dict(retract_in=0.0),
    dict(search_in=0.05, latch_in=0.1),
])
def test_settings_are_range_checked(bad):
    assert ProbeSettings(**bad).problem()
    assert why(settings=ProbeSettings(**bad))


def test_call_line_is_one_subroutine_call_in_current_units():
    st = ProbeSettings(1.0, 10.0, 1.0, 0.05, 0.1)
    assert call_line(st, "G20") == \
        "o<mill_probe_z> call [1.0000] [10.0000] [1.0000] [0.0500] [0.1000]"
    assert call_line(st, "G21") == \
        "o<mill_probe_z> call [25.4000] [254.0000] [25.4000] [1.2700] [2.5400]"


def test_proposed_offset_makes_the_surface_read_the_value():
    trip, tlo, g92 = -1.2345, 2.5, 0.1
    z = proposed_work_z(trip, tlo, g92, 0.0)
    assert trip - z - g92 - tlo == pytest.approx(0.0)
    z = proposed_work_z(trip, tlo, g92, 0.75)          # e.g. the top of a 0.75 in stock
    assert trip - z - g92 - tlo == pytest.approx(0.75)


def test_read_probe_config(tmp_path):
    p = tmp_path / "m.ini"
    p.write_text("[PROBE]\nWORK_PROBE = 1\nTOOL_SETTER = 0\nWORK_PROBE_TOOL = 99\n")
    assert read_probe_config(str(p)) == ProbeConfig(True, False, 99)
    p.write_text("[EMC]\n")
    assert read_probe_config(str(p)) == ProbeConfig()
