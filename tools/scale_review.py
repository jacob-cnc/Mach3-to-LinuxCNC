"""Review F09 signed raw-count observations offline. Never writes a profile."""
import argparse
import csv
from fractions import Fraction
import json
import sys
from pathlib import Path

from import_scale_log import intervals

FIELDS = "axis,phase,travel_mm,enc0_delta,enc1_delta,enc2_delta,evidence_id".split(",")
PHASES = ("rest", "positive", "negative")
ENDPOINTS = [f"enc{i}_{when}" for when in ("start", "end") for i in range(3)]
RAW_FIELDS = FIELDS[:3] + ENDPOINTS + ["evidence_id"]


def evaluate(stream, tolerance, log=None, *, unused=None):
    reader = csv.DictReader(stream)
    if reader.fieldnames not in (FIELDS, RAW_FIELDS) or tolerance < 0:
        raise ValueError("Use the F09 header and a nonnegative count tolerance")
    captured = None
    if log is not None:
        if reader.fieldnames != RAW_FIELDS:
            raise ValueError("Log comparison requires the endpoint worksheet")
        captured = {r[-1]: r for r in intervals(log)}
    rows = {}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("Wrong column count")
        row = {k: v.strip() for k, v in row.items()}
        key = row["axis"], row["phase"]
        if key in rows or key[0] not in tuple("XYZ") or key[1] not in PHASES:
            raise ValueError(f"Duplicate or unknown observation {key}")
        if not all(row.values()) or row["evidence_id"] == "?":
            raise ValueError(f"Missing observation or evidence for {key}")
        source = row["evidence_id"]
        if captured is None and source.startswith("log-") and "-row-" in source:
            raise ValueError("Provide the original Diagnostics export with --log")
        travel = Fraction(row["travel_mm"])
        if (travel > 0) - (travel < 0) != {"rest": 0, "positive": 1, "negative": -1}[key[1]]:
            raise ValueError(f"Travel sign disagrees with {key}")
        if reader.fieldnames == RAW_FIELDS:
            counts = [int(row[name]) for name in ENDPOINTS]
            if captured is not None:
                if source not in captured:
                    raise ValueError(f"Unknown or reused log interval for {key}")
                interval = captured.pop(source)
                if interval[0] and tuple(interval[:2]) != key:
                    raise ValueError(f"Axis or phase differs from log for {key}")
                if counts != interval[3:9]:
                    raise ValueError(f"Endpoint counts differ from log for {key}")
            if any(not -(2**31) <= n < 2**31 for n in counts):
                raise ValueError(f"Expected signed 32-bit counts for {key}")
            delta = [end - start for start, end in zip(counts[:3], counts[3:])]
            if any(abs(n) >= 2**31 for n in delta):
                raise ValueError(f"Possible counter wrap or reset for {key}")
        else:
            delta = [int(row[f"enc{i}_delta"]) for i in range(3)]
        rows[key] = travel, delta, row["evidence_id"]
    if len(rows) != 9:
        raise ValueError("Need rest and both directions for X, Y and Z")

    result = {}
    for channel, axis in enumerate("XYZ"):
        issues, ratios, sources = [], [], []
        observations = {}
        possible = {5080, -5080, 20320, -20320}
        for phase in PHASES:
            travel, delta, source = rows[axis, phase]
            sources.append(source)
            active = [i for i, count in enumerate(delta) if count]
            observations[phase] = dict(evidence_id=source, travel_mm=str(travel), raw_deltas=delta,
                                       active_channels=active)
            if not travel:
                if active:
                    issues.append(f"rest drift on {active}")
                continue
            if active != [channel]:
                issues.append(f"{phase} expected ENC{channel} alone, observed {active}")
            inches = travel / Fraction(127, 5)
            ratios.append(delta[channel] / inches)
            possible = {scale for scale in possible
                        if abs(delta[channel] - inches * scale) <= tolerance}
        if ratios[0] * ratios[1] <= 0:
            issues.append("missing counts or inconsistent direction")
        if len(possible) != 1:
            issues.append("no unique signed pitch fits both passes")
        result[axis] = dict(channel=channel, evidence=sources, observations=observations,
                            log_endpoints_matched=captured is not None,
                            count_tolerance=tolerance,
                            observed_counts_per_inch=[str(r) for r in ratios],
                            candidate_counts_per_inch=None if issues else possible.pop(),
                            holds=issues)
    if captured and unused is not None:
        for source, row in captured.items():
            delta = [end - start for start, end in zip(row[3:6], row[6:9])]
            label = f"{row[0]} {row[1]}" if row[0] else "unlabeled"
            unused(f"Unselected F09 log row {source.rsplit('-', 1)[1]} ({label}), "
                   f"ENC0/1/2 deltas {delta}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--log", type=Path, help="Original JSON export for imported intervals")
    parser.add_argument("--count-tolerance", type=int, required=True)
    args = parser.parse_args()
    try:
        with args.sheet.open(encoding="utf-8-sig", newline="") as stream:
            report = evaluate(stream, args.count_tolerance, args.log.read_bytes() if args.log else None,
                              unused=lambda message: print(message, file=sys.stderr))
    except (ValueError, TypeError, KeyError, ZeroDivisionError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(any(r["holds"] for r in report.values())))
