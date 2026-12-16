"""P5.4 offline review of synchronized 7I73 byte counters and accepted wheel deltas."""
import argparse
import csv
import json
from pathlib import Path

from panel_buffer import Transfer, WheelBuffer

FIELDS = "tick,valid,selector,raw_x,raw_y,raw_z,accepted_x,accepted_y,accepted_z".split(",")


PHASES = "board_fresh,running_at_read,running_after_write,faults_after_write,read_x,read_y,read_z".split(",")


def transfer(row, tick):
    if any(row[k] not in ("0", "1") for k in PHASES[:3]):
        raise ValueError(f"Invalid transfer flags at tick {tick}")
    faults = int(row["faults_after_write"])
    counts = tuple(int(row[k]) for k in PHASES[4:])
    if faults < 0 or any(not 0 <= value <= 255 for value in counts):
        raise ValueError(f"Invalid fault count or counter byte at tick {tick}")
    return Transfer(tick, *(row[k] == "1" for k in PHASES[:3]), faults, counts)


def review(stream, bound):
    if not 1 <= bound < 128:
        raise ValueError("Need an independent maximum of 1 to 127 counts per tick")
    reader = csv.DictReader(stream)
    buffered = reader.fieldnames == FIELDS + PHASES
    buffer = WheelBuffer()
    published = None
    fault_ticks = 0
    if not buffered and reader.fieldnames != FIELDS:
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
        if buffered:
            frame = transfer(row, tick)
            expected_frame = buffer.step(frame)
            observed = tuple(int(row["raw_" + a]) for a in "xyz")
            if any(not 0 <= value <= 255 for value in observed):
                raise ValueError(f"Invalid published byte at tick {tick}")
            if (row["valid"] == "1") != (expected_frame is not None):
                issues.append(f"tick {tick} validity differs from buffered transfer")
            target = published if expected_frame is None else expected_frame
            if target is not None and observed != target:
                issues.append(f"tick {tick} expected buffered XYZ {target}, observed {observed}")
            published = observed
            if frame.board_fresh and frame.running_at_read and frame.faults_after_write:
                fault_ticks += 1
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
    if buffered and not fault_ticks:
        issues.append("Need a post-write fault during a running read")
    if buffered and buffer.pending is None:
        issues.append("Need a qualified final transfer")
    if not fresh_motion:
        issues.append("Need a matching fresh count after recovery")
    if not recovered or previous is None or previous[0] not in (1, 2, 3, 4):
        issues.append("Need a loss, recovery and final valid selector")
    return dict(buffered=buffered, post_write_fault_ticks=fault_ticks, samples=total, invalid_samples=lost, recoveries=recovered,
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
