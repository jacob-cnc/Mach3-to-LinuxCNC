"""Handwheel jogging logic: three fixed XYZ wheels, one knob, two modes.

Mirrors the fixed operator panel contract (PROJECT_PLAN "Fixed operator
panel", software-interface.md rows P00-P02 and P06):

* P00/P01/P02 are signed counts, one wheel per axis, XYZ order. Each channel
  keeps its own count origin and is *rebased* (origin := current count) on
  reconnect or re-enable, so counts turned while jogging was not allowed are
  discarded and never replayed.
* The software selects Incremental or Velocity mode. The physical knob (P06)
  selects the response at each detent:
    - Incremental: exact travel per count. The axis completes every count.
    - Velocity:    the same scale, but LinuxCNC jog-vel-mode semantics: when
                   the wheel stops the axis decelerates and unused counts are
                   dropped. Turning faster requests faster travel within the
                   axis limit. This is not a constant-speed command.
* A mode change requested while anything is moving is held as *pending* and
  applied at rest, without a prompt.
* Everything is inches. The display unit (IN/MM) is not an input to this
  module, so toggling it cannot change physical response.

The mock backend runs this logic as a stand-in for the future HAL wheel
chain. In live operation the same decisions live in HAL; this module then
only describes what the GUI should display.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class JogMode(Enum):
    INCREMENTAL = "incremental"
    VELOCITY = "velocity"


@dataclass(frozen=True)
class KnobDetent:
    """One physical detent of the shared jog knob (P06).

    increment_in: travel per wheel count in Incremental mode (inches).
    velocity_scale_in: travel per count in Velocity mode (inches). Turning
        faster therefore requests proportionally faster travel.
    """
    id: int
    increment_in: float
    velocity_scale_in: float


# SIMULATED VALUES, SIMULATION ONLY. The response at each detent must be
# specified and approved before live testing (PROJECT_PLAN "Jog behavior").
# Detent 4 (0.100 in/count = 10 in per 100-detent turn) must not become a live
# default (Codex panel contract B). Nothing outside the mock reads this table.
KNOB_DETENTS: tuple[KnobDetent, ...] = (
    KnobDetent(1, 0.0001, 0.0005),
    KnobDetent(2, 0.0010, 0.0020),
    KnobDetent(3, 0.0100, 0.0100),
    KnobDetent(4, 0.1000, 0.0400),
)
DETENT_BY_ID = {d.id: d for d in KNOB_DETENTS}

# Velocity mode: a wheel with no new counts for this long counts as stopped.
WHEEL_STOP_TIMEOUT_S = 0.10


class WheelChannel:
    """Signed count channel with its own origin.

    ``modulus`` supports wrapping hardware counters (e.g. an 8-bit 7I73 delta
    register): a delta larger than half the modulus is taken as a wrap. The
    mock uses an unbounded integer (modulus None).
    """

    def __init__(self, modulus: Optional[int] = None) -> None:
        self.modulus = modulus
        self._origin: Optional[int] = None

    @property
    def has_origin(self) -> bool:
        return self._origin is not None

    def rebase(self, raw: int) -> None:
        """Forget everything up to ``raw``: no deferred counts survive."""
        self._origin = raw

    def take(self, raw: int) -> int:
        """Counts since the last take/rebase. The first call only rebases."""
        if self._origin is None:
            self._origin = raw
            return 0
        delta = raw - self._origin
        if self.modulus:
            half = self.modulus // 2
            delta = ((delta + half) % self.modulus) - half
        self._origin = raw
        return delta


@dataclass(frozen=True)
class JogRequest:
    """Travel requested for one axis this cycle (inches, signed)."""
    axis: int
    distance_in: float
    mode: JogMode


class JogController:
    """Turns wheel counts + knob + mode into per-axis jog requests."""

    def __init__(self, modulus: Optional[int] = None) -> None:
        self.channels = [WheelChannel(modulus) for _ in range(3)]
        self._mode = JogMode.INCREMENTAL
        self._pending: Optional[JogMode] = None
        self._enabled = False
        self.last_reject_reason = ""

    # -- mode ------------------------------------------------------------
    @property
    def mode(self) -> JogMode:
        return self._mode

    @property
    def pending_mode(self) -> Optional[JogMode]:
        return self._pending

    def request_mode(self, mode: JogMode, at_rest: bool) -> bool:
        """Select Incremental/Velocity. Applied immediately at rest,
        otherwise held as pending. Returns True if applied now."""
        if mode is self._mode:
            self._pending = None
            return True
        if at_rest:
            self._mode = mode
            self._pending = None
            return True
        self._pending = mode
        return False

    def apply_pending_if_rest(self, at_rest: bool) -> bool:
        if self._pending is not None and at_rest:
            self._mode = self._pending
            self._pending = None
            return True
        return False

    # -- counts ------------------------------------------------------------
    def rebase_all(self, raw_counts: tuple[int, int, int]) -> None:
        for ch, raw in zip(self.channels, raw_counts):
            ch.rebase(raw)

    def process(self, raw_counts: tuple[int, int, int], detent_id: Optional[int],
                eligible: bool, reason: str = "") -> list[JogRequest]:
        """One service cycle.

        eligible: machine is in a state that permits manual jogging. While
            not eligible all channels are rebased so nothing is deferred.
        detent_id: P06 code, None or unknown = invalid knob -> no motion.
        """
        if not eligible:
            self.rebase_all(raw_counts)
            self._enabled = False
            self.last_reject_reason = reason or "jog not permitted"
            return []
        if not self._enabled:
            # Fresh enable: start counting from here, never from the past.
            self.rebase_all(raw_counts)
            self._enabled = True
            self.last_reject_reason = ""
            return []
        detent = DETENT_BY_ID.get(detent_id) if detent_id is not None else None
        if detent is None:
            self.rebase_all(raw_counts)
            self.last_reject_reason = "jog knob not on throws 1-4"
            return []
        self.last_reject_reason = ""
        scale = (detent.increment_in if self._mode is JogMode.INCREMENTAL
                 else detent.velocity_scale_in)
        out = []
        for axis, (ch, raw) in enumerate(zip(self.channels, raw_counts)):
            n = ch.take(raw)
            if n:
                out.append(JogRequest(axis, n * scale, self._mode))
        return out

    def disable(self) -> None:
        """Force a rebase on the next eligible cycle (reconnect, re-enable)."""
        self._enabled = False


def per_count_travel_in(detent_id: Optional[int], mode: JogMode) -> Optional[float]:
    """Physical travel per count for display. Unit-independent."""
    d = DETENT_BY_ID.get(detent_id) if detent_id is not None else None
    if d is None:
        return None
    return d.increment_in if mode is JogMode.INCREMENTAL else d.velocity_scale_in
