"""Display-unit state (Industry CAM UnitState pattern, inch default).

Adapted from Industry CAM gui/unit_state.py (ff97050, also carried by the mill
prototype). Changes: backed by machine.units so conversion lives in one
non-Qt module; an instance per window instead of a module singleton (tests);
explicit set_units(); increment formatting that never rounds.

Changing units emits ``changed`` and nothing else. It must never issue a
backend command, rewrite G-code or change interpreter state.
"""

from __future__ import annotations

from PyQt5.QtCore import QObject, pyqtSignal

from machine import units as U
from machine.units import DisplayUnits


class UnitState(QObject):
    about_to_change = pyqtSignal(object)  # emitted first: resolve edits
    changed = pyqtSignal(object)          # DisplayUnits

    def __init__(self, units: DisplayUnits = DisplayUnits.INCH) -> None:
        super().__init__()
        self._units = units

    @property
    def units(self) -> DisplayUnits:
        return self._units

    @property
    def is_metric(self) -> bool:
        return self._units is DisplayUnits.MM

    def set_units(self, units: DisplayUnits) -> None:
        if units is not self._units:
            self.about_to_change.emit(units)
            self._units = units
            self.changed.emit(units)

    def toggle(self) -> None:
        self.set_units(DisplayUnits.INCH if self.is_metric else DisplayUnits.MM)

    # formatting helpers ---------------------------------------------------
    @property
    def suffix(self) -> str:
        return self._units.value

    def length(self, value_in: float, sign: bool = True) -> str:
        return U.format_length(value_in, self._units, sign)

    def increment(self, value_in: float) -> str:
        return U.format_increment(value_in, self._units)

    def feed(self, value_in_min: float) -> str:
        return U.format_feed(value_in_min, self._units)

    def to_display(self, value_in: float) -> float:
        return U.to_display(value_in, self._units)

    def from_display(self, value: float) -> float:
        return U.from_display(value, self._units)
