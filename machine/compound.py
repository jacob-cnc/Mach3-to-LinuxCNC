"""Compound jog: one handwheel drives two axes along a line or an arc of 1-4 quarters.

Ported from the lathe (Industry CAM Engine hal/compound_logic.py and
hal/compound_router.py, machine-verified there) and generalised for the mill
(Jacob, 2026-12-16): any plane (XY, XZ, YZ) instead of the lathe's fixed XZ,
no radius/diameter handling, three-axis soft limits, and the mill's single
jog scale (one knob P06 sets travel per count for every axis).

Frame and units: machine coordinates, inches. In a plane (A, B) the first
axis A runs right and B runs up, as in the position viewer:

* Linear: travel along ``angle_deg`` measured counter-clockwise from +A
  (0 = +A, 90 = +B, 180 = -A, -90 = -B). A positive wheel count moves along
  that direction, a negative count back.
* Arc: a circular arc of ``radius`` spanning 1 to 4 quarters (Jacob,
  2026-12-16 23:07Z: a mill needs more than the lathe's single quarter). The
  first quarter is NE/NW/SW/SE with the tool on one END of it ("A end" or
  "B end"); positive counts move from that end towards the other and carry on
  round into the next quarters in the same direction. The angle is clamped to
  the span, so one count can never run past the end. 4 quarters is a full
  circle back to the start.

The engine turns the drive wheel's raw count into cumulative per-axis jog
counts. The backend routes those counts to the two axes in place of their own
wheels (mock: in software; SIM: HAL muxes, see config/sim/mill-panel-sim.hal).
The emitted counts are quantised to the jog scale and the virtual position
advances by exactly what was emitted, so it matches where motion is headed.

No Qt, no HAL: fully testable in isolation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional

PLANE_AXES = {"XY": (0, 1), "XZ": (0, 2), "YZ": (1, 2)}
AXIS_NAMES = "XYZ"
LINEAR_PRESETS = (0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0)


class Quadrant(Enum):
    NE = (1, 1)
    NW = (-1, 1)
    SW = (-1, -1)
    SE = (1, -1)


class ArcStart(Enum):
    A_END = "a"      # tool on the end that lies along the plane's first axis
    B_END = "b"      # tool on the end that lies along the plane's second axis


def normalise_angle(angle_deg: float) -> float:
    """Angle in (-180, 180]."""
    a = math.fmod(float(angle_deg), 360.0)
    if a <= -180.0:
        a += 360.0
    elif a > 180.0:
        a -= 360.0
    return a


MAX_QUARTERS = 4


def arc_geometry(quadrant: Quadrant, start: ArcStart) -> tuple:
    """(start angle, direction) of the arc in the plane: polar angle of the
    tool about the centre, and +1 counter-clockwise / -1 clockwise."""
    sa, sb = quadrant.value
    a_end = 0.0 if sa > 0 else math.pi
    b_end = math.pi / 2 if sb > 0 else -math.pi / 2
    if start is ArcStart.A_END:
        return a_end, sa * sb
    return b_end, -sa * sb


class ArcPath:
    """Arc of 1-4 quarters in one plane (A right, B up)."""

    def __init__(self) -> None:
        self.center = (0.0, 0.0)
        self.radius = 0.0
        self.quadrant = Quadrant.NE
        self.start = ArcStart.A_END
        self.quarters = 1
        self.theta0 = 0.0
        self.direction = 1
        self.u = 0.0          # 0 at the start .. quarters * pi/2 at the far end

    @property
    def span(self) -> float:
        return self.quarters * math.pi / 2

    def activate(self, pos_a: float, pos_b: float, radius: float,
                 quadrant: Quadrant, start: ArcStart, quarters: int = 1) -> None:
        if not radius > 0.0 or not math.isfinite(radius):
            raise ValueError("arc radius must be positive")
        if int(quarters) != quarters or not 1 <= quarters <= MAX_QUARTERS:
            raise ValueError("arc must span 1 to 4 quarters")
        self.radius, self.quadrant, self.start = float(radius), quadrant, start
        self.quarters = int(quarters)
        self.theta0, self.direction = arc_geometry(quadrant, start)
        sa, sb = quadrant.value          # exact centre: the start is on an axis
        self.center = ((pos_a - sa * radius, pos_b) if start is ArcStart.A_END
                       else (pos_a, pos_b - sb * radius))
        self.u = 0.0

    def point(self, u: float) -> tuple:
        phi = self.theta0 + self.direction * u
        return (self.center[0] + self.radius * math.cos(phi),
                self.center[1] + self.radius * math.sin(phi))

    def target(self, count_delta: int, travel: float) -> tuple:
        """(new_u, (a, b)) after ``count_delta`` counts of path length ``travel``."""
        u = min(max(self.u + count_delta * travel / self.radius, 0.0), self.span)
        return u, self.point(u)

    def points(self, n: int = 40) -> list:
        n = n * self.quarters
        return [self.point(self.span * i / n) for i in range(n + 1)]


# Stay this far inside the soft limits. LinuxCNC 2.9.6 axis.c drops a wheel
# increment that would pass a limit (and `break`s, deferring later axes to the
# next tick), so a target exactly on the limit must never round past it.
LIMIT_MARGIN_IN = 1e-6
# At rest, the engine's virtual position must match the machine within this,
# else counts were lost (limit, disabled jog, scale mismatch): end the session.
DRIFT_TOLERANCE_IN = 0.001


def within(limits, pos3) -> bool:
    return all(lo + LIMIT_MARGIN_IN <= v <= hi - LIMIT_MARGIN_IN
               for (lo, hi), v in zip(limits, pos3))


@dataclass(frozen=True)
class CompoundStep:
    totals: tuple          # cumulative output counts for X, Y, Z since start()
    counts: tuple          # counts emitted this step, X, Y, Z
    distance: float        # cumulative path distance, inches


class CompoundEngine:
    """Drive-wheel counts in, cumulative per-axis jog counts out."""

    def __init__(self) -> None:
        self.active = False
        self.plane = "XY"
        self.mode = "linear"
        self.angle_deg = 45.0
        self.arc = ArcPath()
        self.limits = ((-1e9, 1e9),) * 3
        self.pos = [0.0, 0.0, 0.0]
        self.totals = [0, 0, 0]
        self.distance = 0.0
        self.suppressed = 0         # counts refused at a soft limit
        self.rejected = 0           # counts refused by the jump guard (logic fault)
        self._last_raw: Optional[int] = None
        self._acc = [0.0, 0.0, 0.0]

    @property
    def axes(self) -> tuple:
        return PLANE_AXES[self.plane]

    def start(self, plane: str, mode: str, pos3, raw_count: int, limits, *,
              angle_deg: float = 45.0, radius: float = 0.25,
              quadrant: Quadrant = Quadrant.NE, start: ArcStart = ArcStart.A_END,
              quarters: int = 1) -> None:
        if plane not in PLANE_AXES:
            raise ValueError(f"unknown plane {plane!r}")
        if mode not in ("linear", "arc"):
            raise ValueError(f"unknown compound mode {mode!r}")
        self.plane, self.mode = plane, mode
        self.angle_deg = normalise_angle(angle_deg)
        self.limits = tuple(tuple(map(float, pair)) for pair in limits)
        self.pos = [float(v) for v in pos3]
        a, b = self.axes
        if mode == "arc":
            self.arc.activate(self.pos[a], self.pos[b], radius, quadrant, start, quarters)
        self.totals = [0, 0, 0]
        self._acc = [0.0, 0.0, 0.0]
        self.distance = 0.0
        self.suppressed = self.rejected = 0
        self._last_raw = int(raw_count)
        self.active = True

    def stop(self) -> None:
        self.active = False

    def path_points(self, n: int = 40) -> list:
        """3D points of the path for a display overlay (machine inches)."""
        a, b = self.axes
        if self.mode == "arc":
            pts2 = self.arc.points(n)
        else:
            t = math.radians(self.angle_deg)
            span = 2.0
            pa, pb = self.pos[a], self.pos[b]
            pts2 = [(pa - span * math.cos(t), pb - span * math.sin(t)),
                    (pa + span * math.cos(t), pb + span * math.sin(t))]
        out = []
        for pa, pb in pts2:
            p = list(self.pos)
            p[a], p[b] = pa, pb
            out.append(tuple(p))
        return out

    def step(self, raw_count: int, travel_per_count: float) -> Optional[CompoundStep]:
        """Process the drive wheel's current raw count.

        ``travel_per_count`` is the jog scale (inches per count), the same
        scale the backend applies to the emitted counts. Returns the step when
        new counts were emitted, else None.
        """
        if not self.active or self._last_raw is None:
            return None
        delta = int(raw_count) - self._last_raw
        self._last_raw = int(raw_count)
        if delta == 0:
            return None
        if not (travel_per_count > 0.0 and math.isfinite(travel_per_count)):
            return None          # no valid scale: never emit motion blind
        a, b = self.axes
        if self.mode == "arc":
            new_u, (ta, tb) = self.arc.target(delta, travel_per_count)
            da, db = ta - self.pos[a], tb - self.pos[b]
        else:
            t = math.radians(self.angle_deg)
            new_u = None
            da = delta * travel_per_count * math.cos(t)
            db = delta * travel_per_count * math.sin(t)
        target = list(self.pos)
        target[a] += da
        target[b] += db
        moving = [i for i, d in ((a, da), (b, db)) if d != 0.0]
        if not all(self.limits[i][0] + LIMIT_MARGIN_IN <= target[i]
                   <= self.limits[i][1] - LIMIT_MARGIN_IN for i in moving):
            self.suppressed += abs(delta)
            return None
        # Jump guard: one step may never move further than the path length it
        # commanded plus a count of quantisation per axis.
        allowed = abs(delta) * travel_per_count + 2.0 * travel_per_count + 1e-6
        if math.hypot(da, db) > allowed:
            self.rejected += abs(delta)
            return None
        if new_u is not None:
            self.arc.u = new_u
        counts = [0, 0, 0]
        for axis, d in ((a, da), (b, db)):
            self._acc[axis] += d / travel_per_count
            n = int(round(self._acc[axis])) if abs(self._acc[axis]) >= 0.5 else 0
            self._acc[axis] -= n
            counts[axis] = n
        if not any(counts):
            return None
        moved = 0.0
        for axis in (a, b):
            self.totals[axis] += counts[axis]
            step_in = counts[axis] * travel_per_count
            self.pos[axis] += step_in
            moved += step_in * step_in
        self.distance += math.sqrt(moved)
        return CompoundStep(tuple(self.totals), tuple(counts), self.distance)


# ======================================================================
# Session controller: interlocks, routing handshake, engine stepping
# ======================================================================

# Jacob (2026-12-16 22:43Z, R19 finding 8): on the real machine compound jog
# runs on knob throws 1-3 only. Throw 4 (0.1 in/count) can stray too far from
# the path between polls, because each axis plans its own move.
LIVE_MAX_THROW = 3


def max_throw_for(backend) -> int:
    from machine.interface import OperatingMode  # noqa: PLC0415
    return LIVE_MAX_THROW if getattr(backend, "mode", None) is OperatingMode.LIVE else 4


def compound_block_reason(s, max_throw: int = 4) -> str:
    """Why compound jog may not run now ('' = it may). Shared by GUI and tests."""
    from machine.interface import Freshness, manual_block_reason  # noqa: PLC0415
    from machine.jog import JogMode, per_count_travel_in  # noqa: PLC0415

    if not s.connected or s.freshness is not Freshness.FRESH:
        return "no fresh machine data"
    r = manual_block_reason(s)
    if r:
        return r
    if not s.all_homed:
        return "home all axes first"
    p = s.panel
    if p.jog_mode is not JogMode.INCREMENTAL or p.pending_jog_mode is not None:
        return "compound jog needs Incremental jog mode"
    if per_count_travel_in(p.knob_detent, p.jog_mode) is None:
        return "jog knob not on throws 1-4"
    if p.knob_detent > max_throw:
        return f"compound jog runs on knob throws 1-{max_throw} on this machine"
    if p.jog_block_reason:
        return p.jog_block_reason
    return ""


@dataclass
class CompoundSettings:
    plane: str = "XY"
    drive: int = 0                 # index into the plane's two axes: 0 = A, 1 = B
    mode: str = "linear"
    angle_deg: float = 45.0
    radius_in: float = 0.25
    quadrant: Quadrant = Quadrant.NE
    start: ArcStart = ArcStart.A_END
    quarters: int = 1              # arc span, 1-4 quarters from the start end

    @property
    def axes(self) -> tuple:
        return PLANE_AXES[self.plane]

    @property
    def drive_axis(self) -> int:
        return self.axes[self.drive]


class CompoundJog:
    """One compound session against a backend.

    ``activate`` asks the backend to route the plane's two axes. The engine
    starts on the NEXT snapshot, after the backend has absorbed the count
    switch with jogging held off; from then on every snapshot turns the drive
    wheel's raw count into cumulative counts for the routed axes. Any
    interlock (see compound_block_reason) ends the session and returns both
    axes to their own wheels.
    """

    def __init__(self, backend, limits_fn) -> None:
        self.backend = backend
        self.limits_fn = limits_fn
        self.settings = CompoundSettings()
        self.engine = CompoundEngine()
        self.state = "off"            # off | arming | active
        self.reason = ""              # why the last session ended or was refused

    @property
    def active(self) -> bool:
        return self.state != "off"

    def activate(self, s) -> str:
        """Start (or restart with new settings). Returns '' or the refusal."""
        why = (self.backend.compound_unavailable_reason()
               or compound_block_reason(s, max_throw_for(self.backend))
               or ("" if s.at_rest else "wait for the axes to stop"))
        limits = None
        if not why:
            try:
                limits = tuple(self.limits_fn() or ())
            except Exception:  # noqa: BLE001
                limits = ()
            if len(limits) != 3:
                why = "travel limits unknown"
        if not why and self.settings.mode == "arc" and not self.settings.radius_in > 0:
            why = "arc radius must be positive"
        if why:
            self.reason = why
            if self.active:
                self.deactivate(why)
            return why
        res = self.backend.set_compound_route(self.settings.axes)
        if not res.ok:
            self.reason = res.reason or "route refused"
            self.state = "off"
            self.engine.stop()
            return self.reason
        self._limits = limits
        self.engine.stop()
        self.state = "arming"
        self.reason = ""
        return ""

    def deactivate(self, reason: str = "") -> None:
        was = self.active
        self.engine.stop()
        self.state = "off"
        if reason:
            self.reason = reason
        if was:
            self.backend.set_compound_route(())

    def update(self, s) -> None:
        if not self.active:
            return
        why = compound_block_reason(s, max_throw_for(self.backend))
        if why:
            self.deactivate(why)
            return
        from machine.jog import per_count_travel_in  # noqa: PLC0415
        cfg = self.settings
        raw = s.panel.wheel_counts[cfg.drive_axis]
        if self.state == "arming":
            if self.backend.compound_settling():
                return                    # wheel jogging still held off: wait
            pos = tuple(a.machine_in for a in s.axes)
            try:
                self.engine.start(cfg.plane, cfg.mode, pos, raw, self._limits,
                                  angle_deg=cfg.angle_deg, radius=cfg.radius_in,
                                  quadrant=cfg.quadrant, start=cfg.start,
                                  quarters=cfg.quarters)
            except ValueError as exc:
                self.deactivate(str(exc))
                return
            self.backend.set_compound_counts((0, 0, 0))
            self.state = "active"
            return
        table = per_count_travel_in(s.panel.knob_detent, s.panel.jog_mode)
        # Use the scale motion actually applies (HAL jog-scale) when the
        # backend can read it; the GUI table is only the offline stand-in.
        hal_scale = self.backend.jog_scale_in()
        scale = table if hal_scale is None else hal_scale
        if hal_scale is not None and table is not None and abs(hal_scale - table) > 1e-12:
            self.deactivate(f"HAL jog scale {hal_scale:g} in differs from the "
                            f"GUI table {table:g} in")
            return
        if s.at_rest and self.engine.distance > 0:
            drift = max(abs(self.engine.pos[i] - s.axes[i].machine_in) for i in cfg.axes)
            if drift > DRIFT_TOLERANCE_IN and raw == self.engine._last_raw:
                self.deactivate(f"machine is {drift:.4f} in off the path (counts lost)")
                return
        step = self.engine.step(raw, scale or 0.0)
        if step is not None:
            self.backend.set_compound_counts(step.totals)
