"""Observe encoder counts and PID outputs in the standalone guest."""
import sys
import time

import hal


def snapshot():
    read = hal.get_value
    if not read("millguard.permit") or read("millguard.fault"):
        raise RuntimeError("unexpected model fault")
    return [(read(f"q-{a}.counts"), read(f"q-{a}.changes"),
             read(f"pid.{a}.feedback") * 5080, read(f"pid.{a}.output"),
             read(f"pulse-{a}.out") * 5080, read(f"pid.{a}.enable")) for a in "xyz"]


def observe(phase):
    sign = -1 if phase == "reversed" else 1
    shifts = (8, -6, 4) if phase in ("corrected", "reversed") else (0, 0, 0)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        before = snapshot()
        time.sleep(0.25)
        after = snapshot()
        ok = True
        for i, (n, changes, fb, v, pulse, enabled) in enumerate(after):
            target = sign * (101.25, -85.5, 62.75)[i]
            ok &= enabled and abs(fb - n) < 1e-8 and abs(n - target) <= 0.75
            if phase == "unfiltered":
                ok &= changes - before[i][1] >= 2 and abs(v) > 0
            else:
                ok &= changes == before[i][1] and v == 0 and abs(n - target) <= 0.51
                ok &= abs(pulse + shifts[i] - n) <= 0.500001
        if ok:
            print("counts", phase, after, "transitions",
                  [a[1] - b[1] for a, b in zip(after, before)], flush=True)
            return
    sys.exit(f"{phase} failed: {before} -> {after}")


if __name__ == "__main__":
    observer = hal.component("count-observer")
    try:
        observer.ready()
        observe(sys.argv[1])
    finally:
        observer.exit()
