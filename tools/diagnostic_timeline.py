"""Read one Mill Diagnostics export in display order without interpreting timestamps."""
import argparse
import json
import math
from pathlib import Path


def timeline(data):
    rows, changes = data["rows"], data["status_changes"]
    if not isinstance(rows, list) or not isinstance(changes, list):
        raise ValueError("Expected row and status arrays")
    missing, omitted = data["missing_rows"], data["discarded_status_changes"]
    if any(type(n) is not int or n < 0 for n in (missing, omitted)):
        raise ValueError("Invalid loss counters")
    events = []
    cursor = 0

    def append_rows(stop):
        nonlocal cursor
        while cursor < stop:
            row = rows[cursor]
            cursor += 1
            if not all(isinstance(row[k], str) for k in
                       ("request", "command", "result", "detail", "local_time")):
                raise ValueError(f"Invalid log row {cursor}")
            events.append(dict(kind="row", number=cursor, record=row))

    for change in changes:
        pos = change["after_rows"]
        if type(pos) is not int or not cursor <= pos <= len(rows):
            raise ValueError("Invalid or out-of-order status position")
        append_rows(pos)
        events.append(dict(kind="status", record=change))
    append_rows(len(rows))
    warnings = []
    if missing:
        warnings.append(f"{missing} missing log rows, positions unknown")
    if omitted:
        warnings.append(f"{omitted} earlier status changes discarded")
    if not changes:
        warnings.append("No status observations")
    return dict(display_session=data["display_session"], exported=data["exported"],
                mode_at_export=data["mode_at_export"], warnings=warnings, events=events)


def feedback_view(report):
    """Keep sample pairs within each observation, including absent readings."""
    def sample(raw):
        if raw is None:
            return None
        if not isinstance(raw, dict):
            raise ValueError("Invalid feedback sample")
        result = {"sequence": raw["sequence"], "timestamp": raw["timestamp"]}
        for field in ("current_in", "peak_in"):
            values = raw[field]
            if not isinstance(values, list) or len(values) != 3:
                raise ValueError(f"Expected XYZ values for {field}")
            for value in values:
                if value is not None and (type(value) not in (int, float)
                                          or not math.isfinite(value)):
                    raise ValueError(f"Invalid reading in {field}")
            result[field] = dict(zip("XYZ", values))
        return result

    observations = []
    for event in report["events"]:
        if event["kind"] != "status":
            continue
        record = event["record"]
        item = {name: record.get(name) for name in (
            "after_rows", "observed_utc", "mode", "connected", "freshness",
            "reported_reason", "mesa_link_trip", "sequence")}
        for key in ("previous_following", "following"):
            item[key] = sample(record.get(key))
        observations.append(item)
    result = {k: v for k, v in report.items() if k != "events"}
    result["observations"] = observations
    if observations and not any(
            value is not None for obs in observations
            for pair in (obs["following"], obs["previous_following"]) if pair
            for field in ("current_in", "peak_in") for value in pair[field].values()):
        result["warnings"] = [*report["warnings"], "No following error samples"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--feedback", action="store_true",
                        help="Show paired XYZ following errors in inches at status changes")
    args = parser.parse_args()
    try:
        report = timeline(json.loads(args.export.read_text(encoding="utf-8-sig")))
        if args.feedback:
            report = feedback_view(report)
    except (OverflowError, OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["warnings"])))
