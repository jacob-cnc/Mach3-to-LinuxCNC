"""Compare surveyed scale windows with an inch XYZ draft without running HAL."""
import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re

from capacity_review import literal_reader

FIELDS = "axis,scale_id,low_mm,high_mm,low_allowance_mm,high_allowance_mm,evidence_id".split(",")


def mm(value):
    """Exact decimal text for values derived only from finite decimal inputs."""
    with localcontext() as ctx:
        ctx.prec = len(str(abs(value.numerator))) + 4 * len(str(value.denominator))
        return format(Decimal(value.numerator) / Decimal(value.denominator), "f")


def review(raw, stream):
    holds = []
    check = literal_reader(raw, holds)
    check("TRAJ", "LINEAR_UNITS", "inch")
    reader = csv.DictReader(stream)
    rows = list(reader)
    if reader.fieldnames != FIELDS or [r["axis"] for r in rows] != list("XYZ"):
        raise ValueError("Use the scale-fit header and one row each for X, Y, Z")
    result = {}
    seen = set()
    for i, row in enumerate(rows):
        axis = row["axis"]
        joint = f"JOINT_{i}"
        limits = [check(section, key, "in inches", "coordinate")
                  for section in (joint, "AXIS_" + axis) for key in ("MIN_LIMIT", "MAX_LIMIT")]
        home, latch = [check(joint, key, "in inches", "coordinate")
                       for key in ("HOME", "HOME_OFFSET")]
        if None in limits or home is None or latch is None:
            continue
        low, high, left, right = limits
        if not low <= left < right <= high or not low <= home <= high:
            holds.append(f"{axis} inconsistent axis, joint or home positions")
            continue
        start = min(low, latch) * Fraction(127, 5)
        end = max(high, latch) * Fraction(127, 5)
        record = result[axis] = dict(required_low_mm=mm(start), required_high_mm=mm(end),
                                     minimum_span_mm=mm(end - start))
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f"{axis} malformed survey row")
        if any(v.strip().upper() in ("", "?", "TBD") for v in row.values()):
            holds.append(f"{axis} incomplete scale survey")
            continue
        serial = row["scale_id"].strip().casefold()
        if serial in seen:
            holds.append(f"{axis} duplicate scale ID")
        seen.add(serial)
        if not all(re.fullmatch(r"[+-]?[0-9]+(?:[.][0-9]+)?", row[k]) for k in FIELDS[2:6]):
            raise ValueError(f"{axis} expected decimal millimetres")
        a, b, before, after = (Fraction(row[k]) for k in FIELDS[2:6])
        if a >= b or min(before, after) <= 0:
            raise ValueError(f"{axis} expected increasing endpoints and positive allowances")
        record.update(scale_id=row["scale_id"], evidence_id=row["evidence_id"])
        for side, margin in (("low", start - a - before), ("high", b - end - after)):
            record[side + "_remaining_mm"] = mm(margin)
            if margin <= 0:
                holds.append(f"{axis} no positive {side} margin after allowance")
    return dict(candidate_sha256=sha256(raw).hexdigest(), axes=result, holds=holds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ini", type=Path)
    parser.add_argument("survey", type=Path)
    args = parser.parse_args()
    try:
        with args.survey.open(encoding="utf-8-sig", newline="") as stream:
            report = review(args.ini.read_bytes(), stream)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["holds"])))
