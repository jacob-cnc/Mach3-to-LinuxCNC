"""Step jog for touch-off while the 7I73 panel is not fitted (Jacob, 2026-12-20).

The live profile has no handwheels until the panel arrives, so touch-off
positioning needs something better than typed MDI. Each press sends ONE
literal MDI line, ``G53 G1 <axis><target> F<feed>``: a machine-coordinate
feed move that changes no modal distance mode or work system. Nothing is
queued: a press is refused while an axis moves, while MDI is refused, or
when the target leaves the soft limits.

Steps follow the display units (0.1/0.01/0.001 in or 1/0.1/0.01 mm); the
move is written in the interpreter's G20/G21 like every other MDI line.
"""

from __future__ import annotations

import math
from typing import Optional

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QButtonGroup, QGridLayout, QHBoxLayout

from gui.components.position_view import travel_limits_in
from gui.components.widgets import Section, big_button, caption
from gui.unit_state import UnitState
from machine.interface import AXIS_LETTERS, CommandResult, MachineBackend, MachineSnapshot, \
    mdi_block_reason
from machine.units import MM_PER_INCH

STEPS_IN = (0.1, 0.01, 0.001)
STEPS_MM = (1.0, 0.1, 0.01)
FEED_IN_MIN = (20.0, 20.0, 10.0)      # X, Y, Z: slow enough to stop by eye


def step_line(s: MachineSnapshot, axis: int, step_in: float, limits: tuple) -> tuple[str, str]:
    """(MDI line, '') or ('', why not). Pure, for tests."""
    why = mdi_block_reason(s)
    if why:
        return "", why
    if not s.at_rest:
        return "", "axis still moving"
    if len(limits) != 3:
        return "", "soft limits unknown: step jog needs the INI travel"
    target = s.axes[axis].machine_in + step_in
    lo, hi = limits[axis]
    if not (math.isfinite(target) and lo - 1e-9 <= target <= hi + 1e-9):
        return "", f"{AXIS_LETTERS[axis]} step would leave the soft limits"
    k = MM_PER_INCH if s.program_units == "G21" else 1.0
    return (f"G53 G1 {AXIS_LETTERS[axis]}{target * k:.4f} F{FEED_IN_MIN[axis] * k:g}", "")


class StepJog(Section):
    message = pyqtSignal(str, str)

    def __init__(self, backend: MachineBackend, units: UnitState) -> None:
        super().__init__("Step jog  (until the panel is fitted)", collapsible=True)
        self.backend = backend
        self.units = units
        self._snap: Optional[MachineSnapshot] = None
        sizes = QHBoxLayout()
        self.size_group = QButtonGroup(self)
        self.size_buttons = []
        for i in range(3):
            b = big_button("", checkable=True)
            self.size_group.addButton(b, i)
            self.size_buttons.append(b)
            sizes.addWidget(b)
        self.size_buttons[1].setChecked(True)
        self.body.addLayout(sizes)
        grid = QGridLayout()
        self.axis_buttons = {}
        for axis in range(3):
            for col, sign in ((0, -1), (1, 1)):
                b = big_button(f"{AXIS_LETTERS[axis]}{'-' if sign < 0 else '+'}")
                b.clicked.connect(lambda _=False, a=axis, sg=sign: self.step(a, sg))
                grid.addWidget(b, axis, col)
                self.axis_buttons[(axis, sign)] = b
        self.body.addLayout(grid)
        note = caption("One press, one move in machine coordinates. Nothing is queued.")
        note.setWordWrap(True)
        self.body.addWidget(note)
        units.changed.connect(lambda _u: self._label())
        self._label()

    def _label(self) -> None:
        steps = STEPS_MM if self.units.is_metric else STEPS_IN
        for b, v in zip(self.size_buttons, steps):
            b.setText(f"{v:g} {self.units.suffix}")

    def step_in(self) -> float:
        i = max(0, self.size_group.checkedId())
        return STEPS_MM[i] / MM_PER_INCH if self.units.is_metric else STEPS_IN[i]

    def step(self, axis: int, sign: int) -> Optional[CommandResult]:
        s = self._snap
        if s is None:
            self.message.emit("Step jog: no machine data", "error")
            return None
        line, why = step_line(s, axis, sign * self.step_in(), travel_limits_in(self.backend))
        if why:
            self.message.emit(f"Step jog refused: {why}", "error")
            return None
        r = self.backend.mdi(line)
        if not r.ok:
            self.message.emit(f"Step jog: {r.status.value} - {r.reason}", "error")
        return r

    def update_snapshot(self, s: MachineSnapshot) -> None:
        self._snap = s
        why = mdi_block_reason(s) or ("" if s.at_rest else "axis still moving")
        for b in self.axis_buttons.values():
            b.setEnabled(not why)
            b.setToolTip(why)
