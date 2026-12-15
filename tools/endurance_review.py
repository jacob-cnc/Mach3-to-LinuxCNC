"""Review one private P9 endurance record. No controller access."""
import argparse
import csv
import json
import re
from datetime import datetime, timedelta
from pathlib import Path


EVENTS = ("unexpected_motion", "missed_deadlines", "communication_faults")
FIELDS = ("run", "start_utc", "end_utc", "active_s", *EVENTS, "evidence")


def utc(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value):
        raise ValueError("expected UTC YYYY-MM-DDTHH:MM:SSZ")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def count(value):
    if not re.fullmatch("[0-9]+", value):
        raise ValueError("expected a nonnegative integer")
    return int(value)


def review(stream, run, start_utc, duration_s, minimum_active_s):
    if not run.strip() or duration_s <= 0 or not 0 <= minimum_active_s <= duration_s:
        raise ValueError("invalid run or planned durations")
    cursor = utc(start_utc)
    end = cursor + timedelta(seconds=duration_s)
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != list(FIELDS):
        raise ValueError("expected " + ",".join(FIELDS))
    totals = dict.fromkeys(EVENTS, 0)
    gaps, failures = [], []
    active = covered = 0
    for row in reader:
        line = reader.line_num
        if None in row or None in row.values() or row["run"] != run:
            raise ValueError(f"line {line} has wrong width or run")
        left, right = utc(row["start_utc"]), utc(row["end_utc"])
        if left < cursor or right <= left or right > end:
            raise ValueError(f"line {line} overlaps, is out of order or outside plan")
        if left > cursor:
            gaps.append(f"missing interval {cursor.isoformat()}Z to {row['start_utc']}")
        cursor = right
        seconds = int((right - left).total_seconds())
        covered += seconds
        if not row["evidence"].strip():
            gaps.append(f"line {line} missing evidence")
        for field in ("active_s", *EVENTS):
            if not row[field].strip():
                gaps.append(f"line {line} missing {field}")
                continue
            value = count(row[field])
            if field == "active_s":
                if value > seconds:
                    raise ValueError(f"line {line} active time exceeds interval")
                active += value
            else:
                totals[field] += value
                if value:
                    failures.append(dict(line=line, event=field, count=value,
                                         start=row["start_utc"], evidence=row["evidence"]))
    if cursor < end:
        gaps.append(f"missing interval {cursor.isoformat()}Z to {end.isoformat()}Z")
    result = "events_recorded" if failures else "incomplete" if gaps else (
        "short_duty" if active < minimum_active_s else "review_required")
    return dict(run=run, start_utc=start_utc, duration_s=duration_s,
                minimum_active_s=minimum_active_s, covered_s=covered,
                recorded_active_s=active, recorded_counts=totals, gaps=gaps,
                failures=failures, result=result, acceptance="unassessed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("run")
    parser.add_argument("start_utc")
    parser.add_argument("duration_s", type=int)
    parser.add_argument("minimum_active_s", type=int)
    args = parser.parse_args()
    try:
        with args.file.open(encoding="utf-8-sig", newline="") as stream:
            report = review(stream, args.run, args.start_utc, args.duration_s, args.minimum_active_s)
    except (ValueError, OSError, csv.Error, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["result"] == "review_required" else 1)
