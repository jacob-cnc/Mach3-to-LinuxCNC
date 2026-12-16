"""P6.3 single-segment review of private, synchronized Cartesian samples."""
import argparse
import csv
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
import re

from measurement_review import MM, length


HEADER = "ns cmd_x cmd_y cmd_z fb_x fb_y fb_z".split()
SOURCES = ("sim-loopback", "step-estimate", "encoder", "synthetic")


def vector(values, unit):
    if len(values) != 3 or unit not in ("in", "mm"):
        raise ValueError("Expected three positions in one declared unit")
    if any(not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", v) for v in values):
        raise ValueError("Expected decimal positions")
    return tuple(Fraction(v) / (MM if unit == "mm" else 1) for v in values)


def difference(a, b):
    return {axis: length(x - y) for axis, x, y in zip("XYZ", a, b, strict=True)}


def review(raw, *, unit, source, start, target, max_gap_ns, measured=None, instrument=None):
    if source not in SOURCES or max_gap_ns <= 0:
        raise ValueError("Invalid feedback source or sample gap")
    if (measured is None) != (instrument is None) or (instrument is not None and not instrument.strip()):
        raise ValueError("Supply independent endpoint and instrument together")
    start, target = vector(start, unit), vector(target, unit)
    if any(start[i] == target[i] for i in (0, 1)):
        raise ValueError("Expected a coordinated XY or XYZ segment")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("Expected " + ",".join(HEADER))
    peaks = {}
    count = gaps = largest = 0
    previous = None
    distinct = set()
    for row in reader:
        if len(row) != 7 or not re.fullmatch("[0-9]+", row[0]):
            raise ValueError(f"Malformed sample at line {reader.line_num}")
        ns = int(row[0])
        cmd, fb = vector(row[1:4], unit), vector(row[4:], unit)
        if source == "sim-loopback" and cmd != fb:
            raise ValueError("Declared direct loopback differs from command")
        if previous is None:
            first_ns, first_cmd, first_fb = ns, cmd, fb
        else:
            delta = ns - previous
            if delta <= 0:
                raise ValueError("Timestamps must strictly increase")
            largest = max(largest, delta)
            gaps += int(delta > max_gap_ns)
        if len(distinct) < 3:
            distinct.add(cmd)
        for axis, command, feedback in zip("XYZ", cmd, fb, strict=True):
            error = command - feedback
            if axis not in peaks or abs(error) > abs(peaks[axis][0]):
                peaks[axis] = (error, ns)
        count += 1
        previous = ns
    if len(distinct) < 3:
        raise ValueError("Need a start, intermediate motion and endpoint")
    return dict(trace_sha256=sha256(raw).hexdigest(), source=source, unit=unit,
                segment="XY" if start[2] == target[2] else "XYZ",
                samples=count, first_ns=first_ns, last_ns=ns, largest_gap_ns=largest,
                allowed_gap_ns=max_gap_ns, gaps=gaps,
                command_start_error=difference(first_cmd, start),
                feedback_start_error=difference(first_fb, start),
                command_end_error=difference(cmd, target),
                feedback_end_error=difference(fb, target),
                independent_end_error=(difference(vector(measured, unit), target)
                                       if measured is not None else None),
                instrument=instrument,
                peak_command_minus_feedback={
                    axis: dict(signed=length(value), absolute=length(abs(value)), ns=stamp)
                    for axis, (value, stamp) in peaks.items()},
                acceptance="unassessed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--unit", required=True, choices=("in", "mm"))
    parser.add_argument("--source", required=True, choices=SOURCES)
    parser.add_argument("--start", required=True, nargs=3)
    parser.add_argument("--target", required=True, nargs=3)
    parser.add_argument("--max-gap-ns", required=True, type=int)
    parser.add_argument("--measured", nargs=3)
    parser.add_argument("--instrument")
    args = vars(parser.parse_args())
    try:
        report = review(args.pop("trace").read_bytes(), **args)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(report["gaps"] > 0))
