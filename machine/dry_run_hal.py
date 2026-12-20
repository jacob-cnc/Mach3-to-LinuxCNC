"""Dry-run spindle inhibit: the HAL side of the air cut (docs/dry-run-design.md 6).

The HAL files (config/live/hm2-7i95t.hal, config/sim/industry-mill-sim.hal)
build the same latch in both profiles:

    dry-run-ok      = dry-run-request AND estop-enable AND machine-is-on
    dry-run-latch   = estop_latch(ok-in = dry-run-ok, reset = dry-run-request)
    dry-run-active  = dry-run-latch.ok-out
    dry-run-inactive = dry-run-latch.fault-out

``dry-run-active`` rises only on a rising edge of the GUI's request while the
machine is on, and drops when the request drops, on E-stop or on machine off.
It never comes back by itself: after a drop the request must fall and rise
again. ``dry-run-inactive`` is the permissive that the spindle output and the
M3 E-stop trip are ANDed with, so the inhibit can only ever force outputs off.
Before the latch has run once it reads false, which holds the spindle off.

This module holds what both backends share: pin names and the arm rule.
"""

from __future__ import annotations

from machine.cycle import ProgramState
from machine.interface import MachineSnapshot, PowerState, link_block_reason

REQUEST_PIN = "dry-run-request"
ACTIVE_PIN = "dry-run-active"
INHIBITED_PIN = "dry-run-spindle-inhibited"

# (pin, type, direction) on the mill-gui component, bound by name to the
# signals of the same name in both profiles' HAL.
DRY_RUN_PINS = (
    (REQUEST_PIN, "BIT", "OUT"),
    (ACTIVE_PIN, "BIT", "IN"),
    (INHIBITED_PIN, "BIT", "IN"),
)
DRY_RUN_NAMES = frozenset(name for name, _, _ in DRY_RUN_PINS)

# A request that HAL has not latched within this time was dropped (E-stop or
# machine off since it was written) and is released so the next arm is an edge.
LATCH_GRACE_S = 0.2


def dry_run_arm_block_reason(s: MachineSnapshot) -> str:
    """Why arming the spindle inhibit is refused now ('' = allowed). Arming
    never moves anything, so homing is not required; it is refused while a
    program or probe cycle is active so the mode never changes mid-run."""
    r = link_block_reason(s)
    if r:
        return r
    if s.power is not PowerState.ON:
        return "machine is not on"
    if s.program_state is not ProgramState.IDLE:
        return f"program {s.program_state.value}: arm dry run while idle"
    if s.probe_busy:
        return "probe cycle running"
    return ""
