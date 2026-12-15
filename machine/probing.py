"""Probing: Z surface with the work probe (register I12), SIM only for now.

The cycle itself runs inside LinuxCNC as one MDI call of the subroutine
``mill_probe_z`` (config/sim/subroutines/mill_probe_z.ngc): fast search down,
back off, slow measure, retract. One call means the interpreter sequences the
moves, not GUI timing. It uses G38.3 and checks the result itself, so it can
restore the modal state before it aborts on "no contact". Values are passed in
the interpreter's current units; the subroutine does not change units.

The GUI then shows the MEASURED machine position separately from the
PROPOSED work offset, and only an explicit Apply writes the offset (PR2).

Device selection (PROJECT_PLAN PR1): both devices reach motion's single probe
input. Until the HAL selects one device per cycle (request R17), the GUI
refuses to start when either device already reads contact, and the snapshot
names which device tripped so an unexpected one can be reported.

Nothing here is released for the machine: LIVE is refused until PR1-PR5.
"""

from __future__ import annotations

import configparser
import math
from dataclasses import dataclass
from typing import Optional

from machine.cycle import ProgramState
from machine.interface import MachineSnapshot, OperatingMode, PowerState, ProbeResult  # noqa: F401

WORK_PROBE = "I12"
TOOL_SETTER = "I13"
SUBROUTINE = "mill_probe_z"


@dataclass(frozen=True)
class ProbeSettings:
    """Cycle parameters, inches and inches per minute."""
    search_in: float = 1.0
    fast_in_min: float = 10.0
    slow_in_min: float = 1.0
    latch_in: float = 0.05
    retract_in: float = 0.10

    LIMITS = {                       # (min, max) accepted for each field
        "search_in": (0.05, 3.0),
        "fast_in_min": (1.0, 30.0),
        "slow_in_min": (0.1, 5.0),
        "latch_in": (0.01, 0.25),
        "retract_in": (0.02, 1.0),
    }

    def problem(self) -> str:
        for name, (lo, hi) in self.LIMITS.items():
            v = getattr(self, name)
            if not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
                return f"{name.replace('_in_min', ' feed').replace('_in', '')} must be " \
                       f"{lo:g} to {hi:g}"
        if self.slow_in_min > self.fast_in_min:
            return "slow feed must not exceed the fast feed"
        if self.latch_in >= self.search_in:
            return "back-off must be shorter than the search distance"
        return ""


@dataclass(frozen=True)
class ProbeConfig:
    """[PROBE] section of the controller INI."""
    work_probe: bool = False
    tool_setter: bool = False
    work_probe_tool: Optional[int] = None


def read_probe_config(ini_path: str) -> ProbeConfig:
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cp.read(ini_path)
    except configparser.Error:
        return ProbeConfig()

    def flag(key):
        return cp.get("PROBE", key, fallback="0").strip().lower() in ("1", "yes", "true")
    try:
        tool = cp.getint("PROBE", "WORK_PROBE_TOOL", fallback=0) or None
    except ValueError:
        tool = None
    return ProbeConfig(flag("WORK_PROBE"), flag("TOOL_SETTER"), tool)


def call_line(settings: ProbeSettings, program_units: str) -> str:
    """The single MDI line that runs the cycle, in the interpreter's units."""
    k = 25.4 if program_units == "G21" else 1.0
    vals = (settings.search_in, settings.fast_in_min, settings.slow_in_min,
            settings.latch_in, settings.retract_in)
    return f"o<{SUBROUTINE}> call " + " ".join(f"[{v * k:.4f}]" for v in vals)


def probe_block_reason(s: MachineSnapshot, mode: OperatingMode, cfg: ProbeConfig,
                       settings: ProbeSettings, z_limits: Optional[tuple] = None,
                       kind: str = "work") -> str:
    """'' if a cycle may start, else why not. ``z_limits``: the INI
    (min, max) for Z in machine inches, if known."""
    if kind == "tool":
        return "tool setter cycle is not built yet"
    if kind != "work":
        return f"unknown probe cycle {kind!r}"
    if mode is OperatingMode.LIVE:
        return "probing on the machine is not released (PR1-PR5)"
    if not s.connected:
        return "no link"
    if not cfg.work_probe or not s.probes.get(WORK_PROBE) or \
            not s.probes[WORK_PROBE].present:
        return "no work probe (I12) is configured"
    if s.power is not PowerState.ON:
        return "machine is not on"
    if not s.all_homed:
        return "home all axes first"
    if s.program_state is not ProgramState.IDLE:
        return "a program is active"
    if not s.at_rest:
        return "axes are moving"
    if s.tool_change_request is not None:
        return "a tool change is waiting"
    if s.probe_busy:
        return "a probe cycle is running"
    for sid, name in ((WORK_PROBE, "work probe"), (TOOL_SETTER, "tool setter")):
        p = s.probes.get(sid)
        if p is not None and p.active:
            return f"the {name} ({sid}) already reads contact: clear it first"
    if cfg.work_probe_tool is None:
        return "INI [PROBE] WORK_PROBE_TOOL is not set"
    if s.tool != cfg.work_probe_tool:
        return f"load the work probe (T{cfg.work_probe_tool}) in the spindle first"
    if abs(s.offsets.tool_length_in) < 1e-12:
        return "tool length compensation (G43) is off: the probe length is not applied"
    why = settings.problem()
    if why:
        return why
    z = s.axes[2].machine_in
    zmin = z_limits[0] if z_limits else None
    if zmin is not None and z - settings.search_in < zmin - 1e-9:
        return (f"search would go below Z travel ({z - settings.search_in:.4f} < "
                f"{zmin:.4f} in machine): jog up or shorten the search")
    return ""


def proposed_work_z(trip_machine_z: float, tool_length_in: float, g92_z_in: float,
                    surface_value_in: float = 0.0) -> float:
    """G5x Z (machine, in) that makes the touched surface read ``surface_value``.

    work Z = machine Z - G5x Z - G92 Z - tool length, so for the surface to
    read v: G5x Z = trip - tool length - G92 Z - v."""
    return trip_machine_z - tool_length_in - g92_z_in - surface_value_in
