"""GUI validation of an idle Cycle Start request (no Qt, unit-testable).

The panel's Start press in IDLE only *requests* a start. The GUI checks the
conditions below and dispatches ``run_program`` at most once per request.
"""

from __future__ import annotations

from dataclasses import dataclass

from machine.cycle import ProgramState
from machine.interface import MachineSnapshot, motion_block_reason


@dataclass(frozen=True)
class EditorStatus:
    """What the G-code editor knows about the program the controller has."""
    loaded_path: str = ""          # path last sent to the controller
    dirty: bool = False            # editor text differs from that file
    preview_current: bool = False  # preview matches the loaded text
    units_declared: bool = False   # G20/G21 before first move


def validate_start(s: MachineSnapshot, ed: EditorStatus) -> str:
    """'' when a start from line one may be dispatched, else the reason."""
    r = motion_block_reason(s)
    if r:
        return r
    if s.program_state is not ProgramState.IDLE:
        return f"program {s.program_state.value}"
    if not s.program_file:
        return "no program loaded"
    if ed.loaded_path and ed.loaded_path != s.program_file:
        return "controller program differs from the editor's loaded file"
    if ed.dirty:
        return "unsaved or unloaded edits: save and load the program first"
    if not ed.loaded_path:
        return "load and review the controller program in Edit for this session"
    if not ed.units_declared:
        return "program does not declare G20/G21 before its first move"
    if not s.all_homed:
        return "machine not homed"
    rs = s.panel.rapid_state
    if rs != "ok":
        # Review C: a blank (5/6), open or doubled rapid selector never starts a cycle.
        what = {"reserved": "on an unassigned position",
                "settling": "still settling"}.get(rs, "invalid (open or two contacts)")
        return f"rapid selector {what}: turn it to 1-4"
    return ""
