"""P4/P6 offline pulse arithmetic. No machine configuration is written."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path

FIELDS = ("axis", "joint", "positive_direction", "full_steps_rev", "microsteps",
          "motor_rev_per_screw_rev", "lead", "lead_unit", "max_feed", "feed_unit",
          "usable_stroke_in", "driver_hz", "board_hz", "steplen_ns", "stepspace_ns",
          "evidence_id")
MM_PER_INCH = Fraction(127, 5)


def positive(key, value):
    try:
        number = Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"Invalid {key}") from exc
    if number <= 0:
        raise ValueError(f"Expected positive {key}")
    if key in ("full_steps_rev", "microsteps", "steplen_ns", "stepspace_ns") and number.denominator != 1:
        raise ValueError(f"Expected whole number for {key}")
    return number


def calculate(row):
    missing = [key for key in FIELDS if not row[key]]
    units = {"lead_unit": ("mm", "in"), "feed_unit": ("mm/min", "in/min")}
    for key, allowed in units.items():
        if row[key] and row[key] not in allowed:
            raise ValueError(f"Invalid {key}")
    numbers = {k: positive(k, v) for k, v in row.items() if v and k not in
               ("axis", "joint", "positive_direction", "lead_unit", "feed_unit", "evidence_id")}
    result = dict(axis=row["axis"], joint=row["joint"], missing=missing, comparison="incomplete")
    if "usable_stroke_in" in numbers:
        result["usable_stroke_in"] = str(numbers["usable_stroke_in"])
    if not all(row[k] for k in ("full_steps_rev", "microsteps", "motor_rev_per_screw_rev",
                                "lead", "lead_unit")):
        return result
    lead = numbers["lead"] / (MM_PER_INCH if row["lead_unit"] == "mm" else 1)
    scale = numbers["full_steps_rev"] * numbers["microsteps"] * numbers["motor_rev_per_screw_rev"] / lead
    result["pulses_per_inch"] = str(scale)
    if not row["max_feed"] or not row["feed_unit"]:
        return result
    feed = numbers["max_feed"] / (MM_PER_INCH if row["feed_unit"] == "mm/min" else 1)
    demand = scale * feed / 60
    result["required_hz"] = str(demand)
    caps = {k: numbers[k] for k in ("driver_hz", "board_hz") if k in numbers}
    if row["steplen_ns"] and row["stepspace_ns"]:
        result.update(steplen_ns=int(numbers["steplen_ns"]), stepspace_ns=int(numbers["stepspace_ns"]))
        caps["timing_hz"] = 10**9 / (numbers["steplen_ns"] + numbers["stepspace_ns"])
    result["headroom_hz"] = {k: str(v - demand) for k, v in caps.items()}
    if any(demand >= cap for cap in caps.values()):
        result["comparison"] = "at or above limit"
    elif not missing:
        result["comparison"] = "below stated limits"
    return result


def evaluate(stream):
    reader = csv.DictReader(stream)
    if reader.fieldnames != list(FIELDS):
        raise ValueError("Use the exact axis sheet header")
    results = []
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("Wrong column count")
        row = {k: v.strip() for k, v in row.items()}
        results.append(calculate(row))
    if [(r["axis"], r["joint"]) for r in results] != [("X", "0"), ("Y", "1"), ("Z", "2")]:
        raise ValueError("Expected X/0, Y/1, Z/2 in order")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    args = parser.parse_args()
    try:
        with args.sheet.open(encoding="utf-8-sig", newline="") as stream:
            results = evaluate(stream)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(results, indent=2))
    return int(any(r["comparison"] != "below stated limits" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
