"""Logical signal dictionary keyed by master I/O register IDs (revision A).

Source of truth: docs/hardware/io-register.md (owned by Codex). This module
mirrors only the *logical* columns (ID, function, direction, signal name).
Physical terminals, firmware resources and Mesa pin names are deliberately
absent: GUI and backend code address functions by register ID and never by
pin. Changes to the register are requested through agent-sync handoff notes,
not made here first. tests/logic/test_signals.py checks this table against
the register document so drift is caught automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

REGISTER_REVISION = "A"

# F06 survey. Positive limits double as home switches in joint order.
SHARED_HOME_LIMITS = ("I01", "I03", "I05")
ABSENT_SWITCHES = ("I00", "I02", "I04", "I06", "I07", "I08")


class Direction(Enum):
    IN = "IN"      # into LinuxCNC
    OUT = "OUT"    # out of LinuxCNC


class Role(Enum):
    MOTION = "motion"            # step/dir: read-only diagnostics
    SPINDLE = "spindle"          # PWM/dir: read-only diagnostics
    LIMIT_HOME = "limit_home"
    SAFETY_STATUS = "status"     # mandatory or optional permissive status
    PANEL_BUTTON = "button"
    PROBE = "probe"
    OUTPUT = "output"            # isolated output: read-only diagnostics
    PANEL_ANALOG = "panel"       # 7I73 wheels, pots and selectors
    SPARE = "spare"              # reserved resource with no software role


@dataclass(frozen=True)
class Signal:
    id: str
    function: str
    direction: Direction
    name: str
    role: Role
    optional: bool = False


_S = Signal
_I, _O = Direction.IN, Direction.OUT

SIGNALS: tuple[Signal, ...] = (
    _S("M01", "X step", _O, "x-step", Role.MOTION),
    _S("M02", "X dir", _O, "x-dir", Role.MOTION),
    _S("M03", "Y step", _O, "y-step", Role.MOTION),
    _S("M04", "Y dir", _O, "y-dir", Role.MOTION),
    _S("M05", "Z step", _O, "z-step", Role.MOTION),
    _S("M06", "Z dir", _O, "z-dir", Role.MOTION),
    _S("S01", "Speed", _O, "spindle-pwm", Role.SPINDLE),
    _S("S02", "Direction", _O, "spindle-dir", Role.SPINDLE),
    _S("I00", "X LIMIT MIN", _I, "x-limit-min", Role.LIMIT_HOME, optional=True),
    _S("I01", "X LIMIT MAX", _I, "x-limit-max", Role.LIMIT_HOME),
    _S("I02", "Y LIMIT MIN", _I, "y-limit-min", Role.LIMIT_HOME, optional=True),
    _S("I03", "Y LIMIT MAX", _I, "y-limit-max", Role.LIMIT_HOME),
    _S("I04", "Z LIMIT MIN", _I, "z-limit-min", Role.LIMIT_HOME, optional=True),
    _S("I05", "Z LIMIT MAX", _I, "z-limit-max", Role.LIMIT_HOME),
    _S("I06", "X HOME", _I, "x-home", Role.LIMIT_HOME, optional=True),
    _S("I07", "Y HOME", _I, "y-home", Role.LIMIT_HOME, optional=True),
    _S("I08", "Z HOME", _I, "z-home", Role.LIMIT_HOME, optional=True),
    _S("I09", "ESTOP OK", _I, "estop-ok", Role.SAFETY_STATUS),
    _S("I10", "CYCLE START", _I, "cycle-start", Role.PANEL_BUTTON),
    _S("I11", "CYCLE PAUSE", _I, "cycle-pause", Role.PANEL_BUTTON),
    _S("I12", "PROBE WORK", _I, "probe-work", Role.PROBE, optional=True),
    _S("I13", "PROBE TOOL", _I, "probe-tool", Role.PROBE, optional=True),
    _S("I14", "VFD FAULT", _I, "vfd-fault", Role.SAFETY_STATUS),
    # Review C/D: manual spindle pump, so I15 has no software role.
    _S("I15", "SPARE", _I, "unassigned", Role.SPARE),
    _S("I16", "DRIVE FAULT", _I, "drive-fault", Role.SAFETY_STATUS, optional=True),
    _S("I17", "MACHINE READY", _I, "machine-ready", Role.SAFETY_STATUS, optional=True),
    _S("O00", "SPINDLE ENABLE", _O, "spindle-enable", Role.OUTPUT),
    _S("O01", "X ENABLE", _O, "x-enable", Role.OUTPUT),
    _S("O02", "Y ENABLE", _O, "y-enable", Role.OUTPUT),
    _S("O03", "Z ENABLE", _O, "z-enable", Role.OUTPUT),
    # Review D: both pumps are manual. Flood and mist stay unmapped.
    _S("O04", "SPARE", _O, "unassigned", Role.SPARE),
    _S("O05", "SPARE", _O, "unassigned", Role.SPARE),
    _S("P00", "MPG X", _I, "mpg-x", Role.PANEL_ANALOG),
    _S("P01", "MPG Y", _I, "mpg-y", Role.PANEL_ANALOG),
    _S("P02", "MPG Z", _I, "mpg-z", Role.PANEL_ANALOG),
    _S("P03", "FEED OVERRIDE", _I, "feed-override", Role.PANEL_ANALOG),
    _S("P04", "SPINDLE OVERRIDE", _I, "spindle-override", Role.PANEL_ANALOG),
    _S("P05", "RAPID SELECT", _I, "rapid-select", Role.PANEL_ANALOG),
    _S("P06", "JOG SELECT", _I, "jog-select", Role.PANEL_ANALOG),
)

BY_ID: dict[str, Signal] = {s.id: s for s in SIGNALS}

# Status inputs whose absence, staleness or fault blocks every motion command.
# I09 (E-stop chain OK) and I14 (VFD fault) are mandatory in revision A.
MANDATORY_STATUS = ("I09", "I14")
OPTIONAL_STATUS = ("I16", "I17")

# Wheels in XYZ order.
WHEEL_IDS = ("P00", "P01", "P02")

# Signals the GUI may only display. No widget may drive any of these.
READ_ONLY_DIAGNOSTICS = tuple(
    s.id for s in SIGNALS if s.role in (Role.MOTION, Role.SPINDLE, Role.OUTPUT))
