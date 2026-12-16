"""P2.3 offline cross-check of XYZ limits, observed pitch and a host stress run."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path

import axis_review
import host_review
import scale_review

FIELDS = "axis,run_id,pid_max_output_ips,stepgen_maxvel_ips,decoded_limit_cps,evidence_id".split(",")


def compare(limits, axes, scales, host, period_ns):
    if type(period_ns) is not int or not 0 < host["deadline_ns"] <= period_ns:
        raise ValueError("Expected a positive deadline no longer than the servo period")
    reader = csv.DictReader(limits)
    if reader.fieldnames != FIELDS:
        raise ValueError("Use the capacity worksheet header")
    rows = list(reader)
    if [r["axis"] for r in rows] != list("XYZ") or len(axes) != 3:
        raise ValueError("Expected X Y Z in order")
    result = {}
    holds = []
    if host["margin_ns"] <= 0 or host["findings"]:
        holds.append("Host timing or acquisition requires review")
    for row, motor in zip(rows, axes):
        if None in row or any(not v or v.strip() in ("", "?", "TBD") for v in row.values()):
            raise ValueError("Incomplete capacity worksheet")
        axis = row["axis"]
        if motor["axis"] != axis or row["run_id"] != host["run_id"]:
            raise ValueError(f"{axis} axis or host run mismatch")
        if motor["missing"]:
            raise ValueError(f"{axis} incomplete pulse evidence")
        pid, step, ceiling = (axis_review.positive(k, row[k]) for k in FIELDS[2:5])
        pitch = Fraction(motor["pulses_per_inch"])
        nominal = Fraction(motor["required_hz"])
        feed = nominal / pitch
        if feed >= min(pid, step):
            holds.append(f"{axis} no correction margin at programmed feed")
        if pid > step:
            holds.append(f"{axis} PID can demand more than stepgen permits")
        # Check the full configured hardware ceiling, even if PID is lower.
        peak = step * pitch
        margins = {k: Fraction(v) + nominal - peak for k, v in motor["headroom_hz"].items()}
        if min(margins.values()) <= 0:
            holds.append(f"{axis} pulse ceiling reached or exceeded")
        record = dict(evidence=row["evidence_id"], feed_ips=str(feed),
                      pid_limit_ips=str(pid), stepgen_limit_ips=str(step),
                      correction_margin_ips=str(min(pid, step) - feed),
                      feed_hz=str(nominal), pid_hz=str(pid * pitch), stepgen_hz=str(peak),
                      pulse_margin_hz={k: str(v) for k, v in margins.items()},
                      decoded_limit_cps=str(ceiling), scale_evidence=scales[axis]["evidence"])
        signed = scales[axis]["candidate_counts_per_inch"]
        if scales[axis]["holds"] or not signed:
            holds.append(f"{axis} unresolved F09 observations")
            record["scale_holds"] = scales[axis]["holds"]
        else:
            counts = step * abs(signed)
            record.update(signed_counts_per_inch=signed, decoded_cps=str(counts),
                          count_margin_cps=str(ceiling - counts),
                          counts_per_period=str(counts * period_ns / 10**9))
            if counts >= ceiling:
                holds.append(f"{axis} decoded count ceiling reached or exceeded")
        result[axis] = record
    return dict(servo_period_ns=period_ns, host=host, axes=result, holds=holds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("limits", "axes", "scales", "host"):
        parser.add_argument(name, type=Path)
    for name in ("period-ns", "deadline-ns", "expected-cycles", "count-tolerance"):
        parser.add_argument("--" + name, type=int, required=True)
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()
    try:
        with args.axes.open(encoding="utf-8-sig", newline="") as f:
            axes = axis_review.evaluate(f)
        with args.scales.open(encoding="utf-8-sig", newline="") as f:
            scales = scale_review.evaluate(f, args.count_tolerance,
                                           args.log.read_bytes() if args.log else None)
        with args.host.open(encoding="utf-8-sig", newline="") as f:
            host = host_review.review(f, deadline_ns=args.deadline_ns,
                                      expected_cycles=args.expected_cycles)
        with args.limits.open(encoding="utf-8-sig", newline="") as f:
            report = compare(f, axes, scales, host, args.period_ns)
    except (ValueError, OSError, csv.Error, KeyError, TypeError, ZeroDivisionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["holds"])))
