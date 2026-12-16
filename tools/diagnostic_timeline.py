"""Read one Mill Diagnostics export in display order without interpreting timestamps."""
import argparse
import json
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    args = parser.parse_args()
    try:
        report = timeline(json.loads(args.export.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["warnings"])))
