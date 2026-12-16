"""Review one saved P2 stress ledger. Never sample or configure a host."""
import argparse
import csv
import json
from pathlib import Path
import re

FIELDS = ("run_id", "first_cycle", "cycles", "max_response_ns", "missed_deadlines",
          "communication_errors", "dropped_samples", "evidence_id")


def review(stream, *, deadline_ns, expected_cycles):
    for value in (deadline_ns, expected_cycles):
        if type(value) is not int or value <= 0:
            raise ValueError("Supply positive integer deadline and planned cycle count")
    reader = csv.DictReader(stream)
    if reader.fieldnames != list(FIELDS):
        raise ValueError("Use the exact host-stress.csv header")
    run = None
    count = peak = 0
    worst = None
    totals = dict.fromkeys(FIELDS[4:7], 0)
    findings = []
    for row in reader:
        line = reader.line_num
        if None in row or any(not (v or "").strip() for v in row.values()):
            raise ValueError(f"Missing or extra field at line {line}")
        if run is None:
            run = row["run_id"]
        if row["run_id"] != run:
            raise ValueError(f"Mixed runs at line {line}")
        for key in FIELDS[1:7]:
            if not re.fullmatch(r"[0-9]+", row[key]):
                raise ValueError(f"Invalid {key} at line {line}")
            row[key] = int(row[key])
        if row["first_cycle"] != count:
            raise ValueError(f"Expected first_cycle {count} at line {line}")
        if not row["cycles"] or not row["max_response_ns"]:
            raise ValueError(f"No timing evidence at line {line}")
        if row["missed_deadlines"] > row["cycles"]:
            raise ValueError(f"More missed deadlines than cycles at line {line}")
        if row["max_response_ns"] > peak:
            peak = row["max_response_ns"]
            worst = row["evidence_id"]
        count += row["cycles"]
        issues = []
        if row["max_response_ns"] > deadline_ns:
            issues.append("response exceeds deadline")
        for key in totals:
            totals[key] += row[key]
            if row[key]:
                issues.append(key)
        if issues:
            findings.append(dict(line=line, evidence=row["evidence_id"], issues=issues))
    if count != expected_cycles:
        raise ValueError(f"Expected {expected_cycles} cycles, received {count}")
    return dict(run_id=run, cycles=count, deadline_ns=deadline_ns, max_response_ns=peak,
                margin_ns=deadline_ns - peak, peak_evidence=worst, **totals, findings=findings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--deadline-ns", required=True, type=int)
    parser.add_argument("--expected-cycles", required=True, type=int)
    args = parser.parse_args()
    try:
        with args.ledger.open(encoding="utf-8-sig", newline="") as stream:
            result = review(stream, deadline_ns=args.deadline_ns, expected_cycles=args.expected_cycles)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(int(bool(result["findings"])))
