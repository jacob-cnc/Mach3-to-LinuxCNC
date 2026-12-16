"""Read settled HAL model values. Never write to the session."""
import math
import sys
import time

import hal


def observe(phase):
    read = hal.get_value
    target = (0.5, -0.25, 0.125)
    bias = (0.125, -0.0625, 0.03125)
    active = phase in ("tracking", "corrected", "reversed")
    fault = phase in ("tripped", "latched")
    permit = active or phase == "qualified"
    deadline = time.monotonic() + 30
    stable = 0
    while time.monotonic() < deadline:
        time.sleep(0.05)
        state = tuple(read("millguard." + name)
                      for name in ("permit", "fault", "reason", "channel"))
        ok = state == (permit, fault, 4 if fault else 0, 3 if fault else 0)
        samples = []
        for i, a in enumerate("xyz"):
            goal = (-1 if phase == "reversed" else 1) * target[i] if active else 0
            offset = bias[i] if phase in ("corrected", "reversed") else 0
            pulse = read(f"pulse-{a}.out")
            measured = read(f"pid.{a}.feedback")
            velocity = read(f"pid.{a}.output")
            enabled = read(f"pid.{a}.enable")
            samples.append((pulse, measured, velocity, enabled))
            ok &= enabled == active and abs(velocity) < 0.0001
            ok &= math.isfinite(pulse) and math.isfinite(measured)
            if not fault:
                ok &= abs(measured - goal) < 0.0001 and abs(pulse - goal + offset) < 0.0001
        stable = stable + 1 if ok else 0
        if stable >= 3:
            print("loop-sim", phase, state, samples, flush=True)
            return
    sys.exit(f"{phase} failed with {state} and {samples}")


if __name__ == "__main__":
    observer = hal.component("loop-observer")
    try:
        observer.ready()
        observe(sys.argv[1])
    finally:
        observer.exit()
