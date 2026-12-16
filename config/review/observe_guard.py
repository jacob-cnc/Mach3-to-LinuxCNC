"""Read-only checkpoint for guard-sim.hal. No writes or motion commands."""
import subprocess
import sys
import time

PINS = ["millguard.permit", "restart.ok-out", "permit-x.and", "permit-y.and",
        "permit-z.and", "millguard.fault", "millguard.reason", "millguard.channel",
        "spindle-run.and"]
EXPECTED = {
    "default": (0, 0, 0, 0, 0, 0, 0, 0, 0),
    "ready": (1, 1, 0, 0, 0, 0, 0, 0, 0),
    "enabled": (1, 1, 1, 1, 1, 0, 0, 0, 0),
    "stopped": (1, 0, 0, 0, 0, 0, 0, 0, 0),
    "trip": (0, 0, 0, 0, 0, 1, 4, 2, 0),
    "running": (1, 1, 1, 1, 1, 0, 0, 0, 1),
}
EXPECTED["latched"] = EXPECTED["trip"]


def read(pin):
    value = subprocess.check_output(["halcmd", "getp", pin], text=True,
                                    timeout=3).strip().upper()
    if value in ("TRUE", "FALSE"):
        return int(value == "TRUE")
    return int(value, 0)


if __name__ == "__main__":
    phase = sys.argv[1]
    time.sleep(0.05)  # Settled snapshots only, never a latency measurement.
    observed = tuple(map(read, PINS))
    if observed != EXPECTED[phase]:
        sys.exit(f"{phase} expected {EXPECTED[phase]}, got {dict(zip(PINS, observed))}")
    print("guard-sim", phase, observed, flush=True)
