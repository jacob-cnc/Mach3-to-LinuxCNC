"""Compare both P9 runs with one independently pinned linear plan, offline only."""
import argparse
import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path

from feature_review import number, rows
from measurement_review import STATIONS, length, reduce_sheet


TARGETS = ("home", *STATIONS)
METRICS = ("position", "spread", "home_spread", "reversal", "thermal", "restart")
HEADER = ["axis", "unit", *TARGETS,
          *(name for metric in METRICS for name in (metric, metric + "_uncertainty"))]


def template(path):
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADER)
        for axis in "XYZ":
            writer.writerow([axis] + [""] * (len(HEADER) - 1))


def compare(plan, digest, raw):
    actual = hashlib.sha256(plan).hexdigest()
    if actual != digest.lower():
        raise ValueError("Linear plan digest mismatch")
    targets, limits = {}, {}
    for axis, unit, *cells in rows(plan, HEADER):
        if axis not in ("X", "Y", "Z") or axis in targets:
            raise ValueError("Expected one plan row per axis")
        values = [number(cell, unit) for cell in cells]
        targets[axis] = dict(zip(TARGETS, values[:4], strict=True))
        if any(value < 0 for value in values[4:]):
            raise ValueError("Limits and uncertainties must be nonnegative")
        limits[axis] = dict(zip(METRICS, zip(values[4::2], values[5::2]), strict=True))
    if set(targets) != set("XYZ"):
        raise ValueError("Missing axis in linear plan")
    report = reduce_sheet(raw)
    sheet = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    for row in sheet:
        if number(row["target"], row["unit"]) != targets[row["axis"]][row["station"]]:
            raise ValueError(f"Target differs from frozen plan at row {sheet.line_num}")

    checks = []
    counts = dict(within=0, overlap=0, outside=0)

    def record(group, metric, observation):
        limit, uncertainty = limits[group["axis"]][metric]
        signed = Fraction(observation["in"])
        magnitude = abs(signed)
        if magnitude + uncertainty <= limit:
            result = "within"
        elif magnitude - uncertainty > limit:
            result = "outside"
        else:
            result = "overlap"
        counts[result] += 1
        context = {k: group[k] for k in ("run", "condition", "axis", "station", "approach")
                   if k in group}
        checks.append(dict(context, metric=metric, observed=length(signed),
                           limit=length(limit), uncertainty=length(uncertainty), result=result))

    for group in report["groups"]:
        if group["station"] == "home":
            record(group, "home_spread", group["spread"])
        else:
            record(group, "position", group["max_abs_error"])
            record(group, "spread", group["spread"])
    for metric, field in (("reversal", "signed"), ("thermal", "warm_minus_cold"),
                          ("restart", "restart_minus_initial")):
        for group in report[metric]:
            record(group, metric, group[field])
    return dict(plan_sha256=actual, raw_sha256=report["raw_sha256"],
                acceptance="unassessed", counts=counts, checks=checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    commands.add_parser("template").add_argument("path", type=Path)
    audit = commands.add_parser("compare")
    audit.add_argument("plan", type=Path)
    audit.add_argument("readings", type=Path)
    audit.add_argument("output", type=Path)
    audit.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        if args.action == "template":
            template(args.path)
        else:
            report = compare(args.plan.read_bytes(), args.sha256, args.readings.read_bytes())
            with args.output.open("x", encoding="utf8") as stream:
                json.dump(report, stream, indent=2)
                stream.write("\n")
            print(report["counts"], "Acceptance unassessed")
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
