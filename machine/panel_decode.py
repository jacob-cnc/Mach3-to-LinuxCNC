"""Panel decode contract (docs/hardware/panel-bom.md "Decode contract", Codex B).

Pure logic, shared by the mock and, later, by whatever HAL-side decoder is
reviewed. It turns raw panel readings into the logical values the backend
uses:

* Override pots (P03 feed, P04 spindle): raw volts -> normalized 0..1 through
  measured low / center / high points, then TWO linear segments with 100 % at
  the center detent. Straight 0-150 % would give 75 % at center.
* Selectors (P05 rapid, P06 jog): one-of-six contacts (review C, 1P6T; active
  low on the panel; here True = contact closed). Exactly one stable closed
  contact on throws 1-4 gives logical code 1-4. Throws 5 and 6 are sensed but
  reserved: state "reserved", no code. Brief transitions between throws are
  suppressed (the last valid code is held). Persistent open or multiple
  contacts are flagged invalid. Neither ever selects maximum rapid or causes
  a jump; for P06 it inhibits wheel commands and forces a rebase, for P05 the
  GUI blocks a new Start.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

# Override ranges (fractions) as (low end, center, high end). Mock-only until
# ergonomic and spindle tests.
FEED_RANGE = (0.0, 1.0, 1.5)
SPINDLE_RANGE = (0.5, 1.0, 1.2)

SELECTOR_SETTLE_S = 0.25       # contacts must be stable this long
SELECTOR_THROWS = 6            # review C: 1P6T, throws 5-6 sensed but blank
ASSIGNED_CODES = (1, 2, 3, 4)
RESERVED_CODES = (5, 6)
CENTER_DEADBAND = 0.02         # normalized half-width snapped to exactly 100 %


@dataclass(frozen=True)
class PotCalibration:
    """Measured raw readings (volts) at the CCW end, center detent, CW end."""
    low: float = 0.0
    center: float = 1.65
    high: float = 3.3
    margin: float = 0.15       # beyond the ends by more than this = invalid

    def normalize(self, raw: Optional[float]) -> Optional[float]:
        """Raw volts -> 0..1 with the center detent at exactly 0.5.
        None for a missing or out-of-range reading."""
        if raw is None or not math.isfinite(raw):
            return None
        if raw < self.low - self.margin or raw > self.high + self.margin:
            return None
        if raw <= self.center:
            n = 0.5 * (raw - self.low) / (self.center - self.low)
        else:
            n = 0.5 + 0.5 * (raw - self.center) / (self.high - self.center)
        return min(1.0, max(0.0, n))


def override_fraction(norm: Optional[float], rng: tuple) -> Optional[float]:
    """Two-segment map: 0 -> low, 0.5 -> 100 %, 1 -> high."""
    if norm is None:
        return None
    lo, mid, hi = rng
    if abs(norm - 0.5) <= CENTER_DEADBAND:
        return mid
    if norm < 0.5:
        return lo + (mid - lo) * (norm / 0.5)
    return mid + (hi - mid) * ((norm - 0.5) / 0.5)


def fraction_to_norm(frac: float, rng: tuple) -> float:
    """Inverse of override_fraction (for simulated panels and tests)."""
    lo, mid, hi = rng
    if frac <= mid:
        return 0.5 * (frac - lo) / (mid - lo)
    return 0.5 + 0.5 * (frac - mid) / (hi - mid)


def contacts_code(contacts: tuple) -> Optional[int]:
    """Exactly one closed contact -> its 1-based code, else None."""
    closed = [i for i, c in enumerate(contacts) if c]
    return closed[0] + 1 if len(closed) == 1 else None


def code_contacts(code: Optional[int], n: int = SELECTOR_THROWS) -> tuple:
    return tuple(code == i + 1 for i in range(n))


class SelectorDecoder:
    """One-of-N selector with transition suppression.

    state: "ok", "settling" (holding last valid during a transition),
    "reserved" (stable on throw 5 or 6) or "invalid" (persistent open /
    multiple contacts). ``raw_code`` is the stable single throw, if any.
    """

    def __init__(self, settle_s: float = SELECTOR_SETTLE_S) -> None:
        self.settle_s = settle_s
        self._raw: Optional[tuple] = None
        self._since = 0.0
        self.code: Optional[int] = None        # last stable valid code
        self.raw_code: Optional[int] = None
        self.state = "invalid"

    def update(self, contacts: tuple, now: float) -> Optional[int]:
        """Returns the code the backend may use, or None when invalid."""
        if contacts != self._raw:
            self._raw = contacts
            self._since = now
        stable = now - self._since >= self.settle_s
        raw_code = contacts_code(contacts) if len(contacts) == SELECTOR_THROWS else None
        if stable:
            self.raw_code = raw_code
            if raw_code is None:
                self.state = "invalid"
                self.code = None
            elif raw_code not in ASSIGNED_CODES:
                self.state = "reserved"
                self.code = None
            else:
                self.state = "ok"
                self.code = raw_code
        elif self.code is not None:
            self.state = "settling"
        return self.code


def selector_state(code: Optional[int]) -> str:
    """State of an already-decoded logical code (HAL side): ok/reserved/invalid."""
    if code in ASSIGNED_CODES:
        return "ok"
    if code in RESERVED_CODES:
        return "reserved"
    return "invalid"
