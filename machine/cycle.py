"""Lathe-style Cycle Start / Cycle Pause logic (register I10 / I11).

Contract (software-interface.md and PROJECT_PLAN "Fixed operator panel"):

Green Cycle Start, one fresh debounced edge after a debounced release:
  * idle             -> request a GUI-validated start from line one
  * eligible pause   -> resume
  * single-block wait-> advance exactly one block
  * running          -> ignored
  * faulted / not ready / unknown -> ignored, with a reason
  A button already held when the logic starts, reconnects or recovers is NOT
  a fresh press: it must be released first.

Red Cycle Pause: requests a feed hold while running. It never resumes (no
toggle). Abort and the hardware E-stop are separate functions.

In live operation HAL owns pause and resume. This module is the reference
behavior for the mock backend and for tests; the GUI dispatches only the
idle start request, after validation, so nothing is dispatched twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

DEFAULT_DEBOUNCE_S = 0.03


class ProgramState(Enum):
    IDLE = "idle"                     # program loaded or not, nothing running
    RUNNING = "running"
    PAUSED = "paused"                 # feed hold, resumable
    STEP_WAIT = "step_wait"           # single block: waiting for next Start
    FAULTED = "faulted"
    NOT_READY = "not_ready"           # e.g. machine off, not homed


class CycleAction(Enum):
    START_REQUEST = "start_request"   # GUI must validate, then dispatch run
    RESUME = "resume"
    STEP = "step"
    HOLD = "hold"


@dataclass(frozen=True)
class CycleEvent:
    action: Optional[CycleAction]     # None = press ignored
    button: str                       # "start" | "pause"
    reason: str = ""


class Debouncer:
    """Reports a level only after it has been stable for ``debounce_s``."""

    def __init__(self, debounce_s: float = DEFAULT_DEBOUNCE_S) -> None:
        self.debounce_s = debounce_s
        self._raw: Optional[bool] = None
        self._since = 0.0
        self.stable: Optional[bool] = None   # None until first stable level

    def update(self, raw: bool, now: float) -> Optional[bool]:
        if raw != self._raw:
            self._raw = raw
            self._since = now
        if now - self._since >= self.debounce_s:
            self.stable = raw
        return self.stable

    def reset(self) -> None:
        self._raw = None
        self.stable = None


class EdgeButton:
    """Debounced button that yields one press per release/press cycle.

    ``armed`` becomes True only after a stable release is seen, so a button
    held through startup or reconnection cannot trigger anything.
    """

    def __init__(self, debounce_s: float = DEFAULT_DEBOUNCE_S) -> None:
        self._deb = Debouncer(debounce_s)
        self.armed = False
        self.pressed = False

    def update(self, raw: bool, now: float) -> bool:
        level = self._deb.update(raw, now)
        if level is None:
            return False
        if not level:
            self.armed = True
            self.pressed = False
            return False
        if level and not self.pressed:
            self.pressed = True
            if self.armed:
                self.armed = False
                return True
        return False

    def reset(self) -> None:
        """Forget history (reconnect): require a fresh release first."""
        self._deb.reset()
        self.armed = False
        self.pressed = False


class CycleLogic:
    def __init__(self, debounce_s: float = DEFAULT_DEBOUNCE_S) -> None:
        self.start = EdgeButton(debounce_s)
        self.pause = EdgeButton(debounce_s)
        self._blocked = False

    def reset(self) -> None:
        self.start.reset()
        self.pause.reset()
        self._blocked = False

    def update(self, start_raw: bool, pause_raw: bool, now: float,
               state: ProgramState, not_ready_reason: str = "") -> list[CycleEvent]:
        events: list[CycleEvent] = []
        # Pause first: if both are pressed together, hold wins.
        if self.pause.update(pause_raw, now):
            if state is ProgramState.RUNNING:
                events.append(CycleEvent(CycleAction.HOLD, "pause"))
            else:
                events.append(CycleEvent(None, "pause", f"pause ignored: {state.value}"))
        # A press can begin under a fault and finish debouncing after it
        # clears. Require a stable release in the recovered state first.
        if self._blocked and not not_ready_reason:
            self.start.reset()
        self._blocked = bool(not_ready_reason)
        if self.start.update(start_raw, now):
            if pause_raw:
                events.append(CycleEvent(None, "start", "start ignored: pause held"))
            elif not_ready_reason:
                events.append(CycleEvent(None, "start", f"start ignored: {not_ready_reason}"))
            elif state is ProgramState.IDLE:
                events.append(CycleEvent(CycleAction.START_REQUEST, "start"))
            elif state is ProgramState.PAUSED:
                events.append(CycleEvent(CycleAction.RESUME, "start"))
            elif state is ProgramState.STEP_WAIT:
                events.append(CycleEvent(CycleAction.STEP, "start"))
            elif state is ProgramState.RUNNING:
                events.append(CycleEvent(None, "start", "start ignored: running"))
            else:
                why = not_ready_reason or state.value
                events.append(CycleEvent(None, "start", f"start ignored: {why}"))
        return events
