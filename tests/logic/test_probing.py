"""machine/probing.py: settings, start checks, call line, offset arithmetic."""

from dataclasses import replace

import pytest

from machine.cycle import ProgramState
from machine.interface import (
    AxisState, MachineSnapshot, OffsetTable, OperatingMode, PowerState, ProbeInput, ToolEntry,
)
from machine.probing import (
    ProbeConfig, ProbeSettings, call_line, probe_block_reason, proposed_work_offset,
    proposed_work_z, read_probe_config,
)

CFG = ProbeConfig(work_probe=True, tool_setter=True, work_probe_tool=99,
                  setter_xy=(14.5, 10.5), setter_zero_z=-3.5, setter_search_in=2.6)


def snap(**kw):
    base = MachineSnapshot(
        mode=OperatingMode.SIM, connected=True, power=PowerState.ON,
        program_state=ProgramState.IDLE,
        axes=tuple(AxisState(machine_in=v, homed=True) for v in (3.0, 2.0, -0.5)),
        tool=99, offsets=OffsetTable(tool_length_in=2.5),
        probes={"I12": ProbeInput(present=True), "I13": ProbeInput(present=True)})
    return replace(base, **kw)


LIMITS = ((0.0, 15.5), (0.0, 11.5), (-3.0, 0.0))


def why(s=None, mode=OperatingMode.SIM, cfg=CFG, settings=ProbeSettings(),
        limits=LIMITS, kind="z_down"):
    return probe_block_reason(s or snap(), mode, cfg, settings, limits, kind)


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
    assert "unknown" in why(kind="edge")
    assert "WORK_PROBE_TOOL" in why(cfg=replace(CFG, work_probe_tool=None))


def test_search_must_stay_inside_travel():
    low = snap(axes=snap().axes[:2] + (AxisState(-2.5, homed=True),))
    assert "leave Z travel" in why(low)
    assert "missing X travel" in why(low, limits=None)
    edge = snap(axes=(AxisState(15.0, homed=True),) + snap().axes[1:],
                tools=(ToolEntry(99, 2.5, 0.157),))
    assert "leave X travel" in why(edge, kind="x_plus")
    assert why(edge, kind="x_minus") == ""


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
        "o<mill_probe> call [2] [-1] [1.0000] [10.0000] [1.0000] [0.0500] [0.1000]"
    assert call_line(st, "G21", "y_plus") == \
        "o<mill_probe> call [1] [1] [25.4000] [254.0000] [25.4000] [1.2700] [2.5400]"
    assert call_line(st, "G20", "work") == call_line(st, "G20", "z_down")


def test_edges_need_the_tip_diameter():
    assert "no diameter" in why(kind="x_minus")
    s = snap(tools=(ToolEntry(99, 2.5, 0.157),))
    assert why(s, kind="x_minus") == ""


@pytest.mark.parametrize("kind, direction", [("x_plus", 1), ("x_minus", -1),
                                             ("y_plus", 1), ("y_minus", -1)])
def test_edge_is_the_contact_plus_the_tip_radius(kind, direction):
    trip, d, g92 = 4.0, 0.2, 0.05
    g5x = proposed_work_offset(kind, trip, 2.5, g92, 0.0, d)
    assert g5x == pytest.approx(trip + direction * 0.1 - g92)     # no tool length in X/Y
    assert proposed_work_offset(kind, trip, 2.5, g92, 1.0, d) == pytest.approx(g5x - 1.0)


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


# ------------------------------------------------------------------ tool setter
def tool_snap(**kw):
    return snap(**{"tool": 1, "tools": (ToolEntry(1, 1.0, 0.25),), **kw})


def test_tool_cycle_ready_and_refusals():
    from machine.probing import tool_block_reason
    assert why(tool_snap(), kind="tool") == ""
    assert "spindle is commanded on" in why(tool_snap(spindle_dir=1), kind="tool")
    assert "no tool in the spindle" in why(tool_snap(tool=0), kind="tool")
    assert "work probe is in the spindle" in why(snap(tools=(ToolEntry(99, 2.5, 0.2),)),
                                                 kind="tool")
    assert "not in the tool table" in why(snap(tool=5), kind="tool")
    assert "SETTER_X" in why(tool_snap(), cfg=replace(CFG, setter_zero_z=None), kind="tool")
    assert "no tool setter" in why(tool_snap(), cfg=replace(CFG, tool_setter=False),
                                   kind="tool")
    assert "not released" in why(tool_snap(), mode=OperatingMode.LIVE, kind="tool")
    assert "leave Z travel" in why(tool_snap(), cfg=replace(CFG, setter_search_in=3.5),
                                   kind="tool")
    assert tool_block_reason(tool_snap(), OperatingMode.SIM, CFG, ProbeSettings()) == ""


def test_tool_call_line_and_length():
    from machine.probing import measured_tool_length, tool_call_line
    st = ProbeSettings(1.0, 10.0, 1.0, 0.05, 0.1)
    assert tool_call_line(CFG, st, "G20") == \
        "o<mill_probe_tool> call [14.5000] [10.5000] [0.0000] [2.6000] [10.0000] [1.0000] [0.0500]"
    assert "[368.3000]" in tool_call_line(CFG, st, "G21")
    assert measured_tool_length(-2.25, CFG) == pytest.approx(1.25)


def test_read_setter_config(tmp_path):
    p = tmp_path / "m.ini"
    p.write_text("[PROBE]\nTOOL_SETTER = 1\nSETTER_X = 1\nSETTER_Y = 2\nSETTER_ZERO_Z = -3.5\n")
    c = read_probe_config(str(p))
    assert c.setter_xy == (1.0, 2.0) and c.setter_zero_z == -3.5 and c.setter_search_in == 2.0


def test_subroutines_have_no_nested_comments():
    """LinuxCNC rejects '(... (...) ...)' at run time ("Nested comment found");
    found in SIM when a setter-cycle comment had parentheses inside."""
    import glob
    import os
    root = os.path.join(os.path.dirname(__file__), "..", "..", "config")
    files = glob.glob(os.path.join(root, "**", "*.ngc"), recursive=True)
    assert files
    for f in files:
        with open(f) as fh:
            for n, line in enumerate(fh, 1):
                depth = 0
                for ch in line:
                    depth += ch == "("
                    assert depth <= 1, f"{f}:{n} nested comment"
                    depth -= ch == ")"


# ------------------------------------------------------------------ bore
def test_bore_message_parse_and_fit():
    from machine.probing import fit_bore, parse_bore_message
    msg = "mill_probe_bore 6.100000 3.900000 5.000000 3.600000"
    c = parse_bore_message(msg, "G20")
    assert c == pytest.approx((6.1, 3.9, 5.0, 3.6))
    assert parse_bore_message("mill_probe_bore 152.4 101.6 0 0", "G21") == \
        pytest.approx((6.0, 4.0, 0.0, 0.0))
    assert parse_bore_message("mill_probe_bore 1 2 x 4", "G20") is None
    assert parse_bore_message("Probe: no contact", "G20") is None
    f = fit_bore(c, 0.2)
    assert f.centre_work == pytest.approx((5.0, 4.3))
    assert (f.diameter_x, f.diameter_y) == pytest.approx((2.4, 1.6))
    assert f.roundness == pytest.approx(0.8)


def test_bore_needs_room_in_all_four_directions_and_no_rotation():
    s = snap(tools=(ToolEntry(99, 2.5, 0.2),))
    assert why(s, kind="bore") == ""
    near_x = replace(s, axes=(AxisState(15.0, homed=True),) + s.axes[1:])
    assert "leave X travel" in why(near_x, kind="bore")
    rotated = replace(s, offsets=OffsetTable(tool_length_in=2.5, rotation_deg=15.0))
    assert "rotated" in why(rotated, kind="bore")


def test_bore_call_line():
    from machine.probing import bore_call_line
    assert bore_call_line(ProbeSettings(1.5, 10.0, 1.0, 0.05, 0.1), "G20") == \
        "o<mill_probe_bore> call [1.5000] [10.0000] [1.0000] [0.0500]"


def test_setter_reference_is_read_from_the_ini(tmp_path):
    from machine.probing import ProbeConfig, proposed_setter_zero, read_probe_config
    ini = tmp_path / "m.ini"
    ini.write_text("[PROBE]\nTOOL_SETTER = 1\nSETTER_X = 1\nSETTER_Y = 2\n"
                   "SETTER_REF_TOOL = 98\nSETTER_REF_LENGTH = 3.25\n")
    cfg = read_probe_config(str(ini))
    assert (cfg.setter_ref_tool, cfg.setter_ref_length) == (98, 3.25)
    assert cfg.setter_zero_z is None                 # calibrating needs no zero yet
    assert proposed_setter_zero(-0.5, cfg) == -3.75
    ini.write_text("[PROBE]\nSETTER_REF_TOOL = x\nSETTER_REF_LENGTH = -1\n")
    cfg = read_probe_config(str(ini))
    assert cfg.setter_ref_tool is None and cfg.setter_ref_length is None
    assert ProbeConfig().setter_ref_tool is None


def test_tip_calibration_uses_only_centred_passes():
    from machine.probing import TIP_REPEAT_LIMIT_IN, tip_calibration
    ring, tip = 1.0, 0.157
    r = (ring - tip) / 2
    off = ((5.1 + r, 5.1 - r - 0.2, 4.3 + 0.9, 4.3 - 0.7),     # pass 1: off centre
           (5.0 + r, 5.0 - r, 4.3 + r, 4.3 - r),
           (5.0 + r, 5.0 - r, 4.3 + r + 0.0001, 4.3 - r))
    cal = tip_calibration(ring, off)
    assert len(cal.estimates) == 4
    assert cal.proposed == pytest.approx(tip - 0.000025, abs=1e-9)
    assert cal.spread == pytest.approx(0.0001) and cal.problem() == ""
    noisy = tip_calibration(ring, off[:2] + ((5.0 + r + TIP_REPEAT_LIMIT_IN * 2, 5.0 - r,
                                              4.3 + r, 4.3 - r),))
    assert "disagree" in noisy.problem()
    assert "not enough" in tip_calibration(ring, off[:1]).problem()


def test_probe_length_from_a_known_plane():
    from machine.probing import probe_length_from_plane, ring_id_problem
    # G54 Z -3 machine, plane reads Z 0.25, probe gauge line tripped at -0.25
    assert probe_length_from_plane(-0.25, 0.25, -3.0, 0.0) == pytest.approx(2.5)
    assert probe_length_from_plane(-0.25, 0.25, -3.1, 0.1) == pytest.approx(2.5)
    assert ring_id_problem(1.0) == "" and ring_id_problem(0.1) and ring_id_problem(5)


@pytest.mark.parametrize("kind", ["work", "z_down", "x_plus", "bore", "corner", "boss",
                                  "tool", "setter_cal"])
def test_probe_requires_stopped_spindle(kind):
    for direction, rpm in ((1, 0), (-1, 0), (0, 1200), (0, -1200), (0, float("nan"))):
        assert "spindle is commanded on" in why(
            snap(spindle_dir=direction, spindle_rpm_cmd=rpm), kind=kind)


@pytest.mark.parametrize("z,reason", [
    (-1.98, "search and latch"), (-0.12, "backoff and retract"),
    (-1.95, ""), (-0.15, ""), (float("nan"), "invalid Z"),
])
def test_two_pass_clearance(z, reason):
    s = snap(axes=snap().axes[:2] + (AxisState(z, homed=True),))
    assert why(s).startswith(reason) if reason else why(s) == ""


def test_edge_clearance_and_rotation():
    s = snap(axes=(AxisState(0.12, homed=True),) + snap().axes[1:],
             tools=(ToolEntry(99, 2.5, 0.157),))
    assert "backoff" in why(s, kind="x_plus")
    rotated = replace(s, offsets=replace(s.offsets, rotation_deg=45))
    assert "rotated" in why(rotated, kind="x_plus")
    assert why(rotated) == ""
    assert "missing Z" in why(limits=LIMITS[:2])


@pytest.mark.parametrize("search,room", [(1.00006, 1.05008), (1.000002, 1.050003)])
def test_clearance_includes_mdi_rounding(search, room):
    s = snap(axes=snap().axes[:2] + (AxisState(-3 + room, homed=True),))
    assert "search and latch" in why(s, settings=ProbeSettings(search_in=search))

@pytest.mark.parametrize("kind", ["z_down", "x_plus", "bore", "corner", "boss",
                                  "tool", "setter_cal"])
def test_sim_needs_complete_ini_limits(kind):
    for limits in (None, (), LIMITS[:2], ((0, float("nan")), *LIMITS[1:]),
                   (*LIMITS[:2], (0, 0)), (*LIMITS[:2], (0, -1))):
        assert "travel limits in SIM" in why(kind=kind, limits=limits)


def test_setter_reserves_slow_pass_and_checks_both_mdi_encodings():
    def check(cfg=CFG, limits=LIMITS):
        return why(tool_snap(), cfg=cfg, limits=limits, kind="tool")

    # the top sits SETTER_TOP_MARGIN_IN (0.001) below the Z soft limit
    assert check(replace(CFG, setter_search_in=2.949)) == ""
    assert "leave Z travel" in check(replace(CFG, setter_search_in=2.95))
    assert "leave Z travel" in check(replace(CFG, setter_search_in=2.94996),
                                    LIMITS[:2] + ((-2.99998, 0.0),))
    assert "Z top" in check(limits=LIMITS[:2] + ((-0.0005, 0.0),))
    assert "X/Y travel" in check(replace(CFG, setter_xy=(14.50006, 10.5)),
                                  ((0, 14.50007),) + LIMITS[1:])
    for invalid in (-0.1, 0.00001, float("nan")):
        assert check(replace(CFG, setter_search_in=invalid))


def test_setter_top_is_strictly_below_the_z_soft_limit():
    """Mill PC, 2026-12-18: G53 G0 Z<exactly MAX_LIMIT> is refused by motion
    ("Exceeded POSITIVE soft limit (0.00010) on joint 2"), so every setter
    cycle failed before probing. The commanded top keeps a margin in both units."""
    from machine.probing import SETTER_TOP_MARGIN_IN, setter_top_in, tool_call_line
    sim = LIMITS[:2] + ((-3.0, 0.0001),)
    top = setter_top_in(sim)
    assert top == pytest.approx(0.0001 - SETTER_TOP_MARGIN_IN) and top < 0.0001
    for units, k in (("G20", 1.0), ("G21", 25.4)):
        line = tool_call_line(CFG, ProbeSettings(), units, top)
        sent = float(line.split("[")[3].rstrip("] ")) / k
        assert sent < 0.0001
    assert why(tool_snap(), cfg=CFG, limits=sim, kind="tool") == ""
