"""P5.4 offline review of synchronized 7I73 byte counters and accepted wheel deltas."""
import argparse
import csv
import json
from pathlib import Path

FIELDS = "tick,valid,selector,raw_x,raw_y,raw_z,accepted_x,accepted_y,accepted_z".split(",")


def review(stream, bound):
    if not 1 <= bound < 128:
        raise ValueError("Need an independent maximum of 1 to 127 counts per tick")
    reader = csv.DictReader(stream)
    if reader.fieldnames != FIELDS:
        raise ValueError("Expected " + ",".join(FIELDS))
    previous = last = None
    was_lost = False
    fresh_motion = False
    issues = []
    total = resets = lost = recovered = wraps = 0
    for row in reader:
        if None in row or None in row.values() or row["valid"] not in ("0", "1"):
            raise ValueError(f"Invalid sample on line {reader.line_num}")
        tick = int(row["tick"])
        if tick < 0 or (last is not None and tick != last + 1):
            raise ValueError(f"Missing or reordered tick at line {reader.line_num}")
        last = tick
        total += 1
        expected = [0, 0, 0]
        if row["valid"] == "0":
            lost += 1
            was_lost = True
            fresh_motion = False
            previous = None
        else:
            selector = int(row["selector"])
            values = [int(row["raw_" + a]) for a in "xyz"]
            if any(not 0 <= v <= 255 for v in values):
                raise ValueError(f"Expected unsigned counter bytes at tick {tick}")
            if selector not in (1, 2, 3, 4):
                previous = None if was_lost else (selector, values)
            else:
                if previous is None:
                    resets += 1
                    if was_lost:
                        recovered += 1
                        was_lost = False
                else:
                    for i, (old, new) in enumerate(zip(previous[1], values)):
                        delta = (new - old + 128) % 256 - 128
                        if abs(delta) > bound:
                            issues.append(f"tick {tick} {'XYZ'[i]} ambiguous or excessive delta")
                        else:
                            wraps += int(delta != new - old)
                            expected[i] = delta
                previous = selector, values
        actual = [int(row["accepted_" + a]) for a in "xyz"]
        if actual != expected:
            issues.append(f"tick {tick} expected {expected}, observed {actual}")
        elif recovered and any(expected):
            fresh_motion = True
    if not fresh_motion:
        issues.append("Need a matching fresh count after recovery")
    if not recovered or previous is None or previous[0] not in (1, 2, 3, 4):
        issues.append("Need a loss, recovery and final valid selector")
    return dict(samples=total, invalid_samples=lost, recoveries=recovered,
                baselines=resets, wraps=wraps, holds=issues)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--max-per-tick", type=int, required=True)
    args = parser.parse_args()
    try:
        with args.trace.open(encoding="utf-8-sig", newline="") as stream:
            result = review(stream, args.max_per_tick)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(int(bool(result["holds"])))
