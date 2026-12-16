"""Compare P9 reference feature records. Reads private files, never a controller."""
import argparse
import csv
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
import re

from measurement_review import MM, length

PLAN = "feature unit nominal lower upper".split()
STAGES = "preview commanded indicated part".split()
DATA = ["run", "feature", "unit", *STAGES, "uncertainty", "evidence",
        "plan_sha256", "program_sha256"]
RUNS = ("initial", "restart")
FEATURES = ("pocket-width", "pocket-depth", "bore-diameter", "bore-circularity",
            "hole-spacing-x", "hole-spacing-y", "profile-width", "profile-height")


def rows(raw, header):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != header:
        raise ValueError(f"Expected columns {header}")
    for i, row in enumerate(reader, 2):
        if len(row) != len(header) or any(not x.strip() for x in row):
            raise ValueError(f"Incomplete or malformed row {i}")
        yield row


def number(text, unit):
    if unit not in ("in", "mm") or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text):
        raise ValueError("Expected a decimal length with unit 'in' or 'mm'")
    return Fraction(text) / (MM if unit == "mm" else 1)


def limits(plan):
    result = {}
    for key, unit, *values in rows(plan, PLAN):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", key) or key in result:
            raise ValueError(f"Invalid or duplicate feature {key}")
        nominal, low, high = (number(v, unit) for v in values)
        if not low <= nominal <= high:
            raise ValueError(f"Nominal outside limits for {key}")
        result[key] = (nominal, low, high)
    if not result:
        raise ValueError("No planned features")
    return result


def digest(raw):
    return sha256(raw).hexdigest()


def compare(plan, data, reviewed, initial, restart):
    if not reviewed.strip() or reviewed != initial or reviewed != restart:
        raise ValueError("Both selected copies must match the nonempty reviewed bytes")
    specs = limits(plan)
    samples = {}
    plan_id, job_id = digest(plan), digest(reviewed)
    for run, key, unit, *values, uncertainty, evidence, spec, job in rows(data, DATA):
        if (spec, job) != (plan_id, job_id):
            raise ValueError(f"Changed plan or program for {run} {key}")
        if run not in RUNS or key not in specs or (run, key) in samples:
            raise ValueError(f"Unexpected or duplicate observation {run} {key}")
        readings = [None if v == "?" else number(v, unit) for v in values]
        u = None if uncertainty == "?" else number(uncertainty, unit)
        if unit not in ("mm", "in") or (u is not None and u < 0):
            raise ValueError(f"Invalid unit or uncertainty for {key}")
        samples[run, key] = (readings, u, evidence)

    def delta(a, b):
        return None if a is None or b is None else length(a - b)

    output = []
    for key, (nominal, low, high) in specs.items():
        item = dict(feature=key, nominal=length(nominal), lower=length(low), upper=length(high))
        for run in RUNS:
            if (run, key) not in samples:
                raise ValueError(f"Missing observation {run} {key}")
            values, u, evidence = samples[run, key]
            part = values[-1]
            relation = "unknown"
            if part is not None and u is not None:
                if part + u < low or part - u > high:
                    relation = "outside"
                elif low <= part - u and part + u <= high:
                    relation = "contained"
                else:
                    relation = "crosses boundary"
            item[run] = dict(evidence=evidence, interval=relation,
                             uncertainty=None if u is None else length(u),
                             missing=[k for k, v in zip(STAGES, values) if v is None],
                             error={k: delta(v, nominal) for k, v in zip(STAGES, values)},
                             step={k: delta(a, b) for k, a, b in
                                   zip(STAGES[1:], values[1:], values)})
        item["restart_minus_initial"] = {
            k: delta(b, a) for k, a, b in zip(STAGES, samples["initial", key][0],
                                              samples["restart", key][0])}
        before, u0, _ = samples["initial", key]
        after, u1, _ = samples["restart", key]
        item["part_change_interval"] = None
        if None not in (before[-1], after[-1], u0, u1):
            # Subtract the initial interval from the restart interval.
            # No assumed independence or cancellation of shared errors.
            change = after[-1] - before[-1]
            lower, upper = change - (u0 + u1), change + (u0 + u1)
            item["part_change_interval"] = dict(
                lower=length(lower), upper=length(upper), includes_zero=lower <= 0 <= upper)
        output.append(item)
    return dict(acceptance="unassessed", program_sha256=digest(reviewed),
                plan_sha256=digest(plan), observations_sha256=digest(data), features=output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--template", action="store_true")
    parser.add_argument("--sheet", nargs=2, type=Path, metavar=("OUTPUT", "REVIEWED"))
    parser.add_argument("--compare", nargs=4, type=Path, metavar=("SHEET", "REVIEWED", "INITIAL", "RESTART"))
    args = parser.parse_args()
    if sum(bool(x) for x in (args.template, args.sheet, args.compare)) != 1:
        parser.error("Select exactly one of --template, --sheet or --compare")
    try:
        if args.template:
            with args.plan.open("x", encoding="utf8", newline="") as out:
                writer = csv.writer(out)
                writer.writerow(PLAN)
                for key in FEATURES:
                    writer.writerow([key, "", "", "", ""])
        elif args.sheet:
            plan = args.plan.read_bytes()
            keys = limits(plan)
            output, reviewed = args.sheet
            program = reviewed.read_bytes()
            if not program.strip():
                raise ValueError("Empty reviewed program")
            with output.open("x", encoding="utf8", newline="") as out:
                writer = csv.writer(out)
                writer.writerow(DATA)
                for run in RUNS:
                    for key in keys:
                        writer.writerow([run, key] + [""] * (len(DATA) - 4)
                                        + [digest(plan), digest(program)])
        else:
            result = compare(args.plan.read_bytes(), *(p.read_bytes() for p in args.compare))
            print(json.dumps(result, indent=2))
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
