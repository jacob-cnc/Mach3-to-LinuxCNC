"""Extract F09 endpoint pairs from a private Diagnostics JSON export."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def intervals(raw):
    report = json.loads(raw)
    if report["mode_at_export"] != "live" or report["missing_rows"] != 0:
        raise ValueError("Expected LIVE diagnostics with no missing log rows")
    digest = hashlib.sha256(raw).hexdigest()
    last = -1
    result = []
    for index, row in enumerate(report["rows"], 1):
        if row["command"] != "F09" or row["result"] != "interval":
            continue
        pair = json.loads(row["detail"])
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"Invalid interval at log row {index}")
        for sample in pair:
            if (not isinstance(sample, list) or len(sample) != 4
                    or any(type(v) is not int for v in sample)
                    or sample[0] <= last
                    or any(not -(2**31) <= v < 2**31 for v in sample[1:])):
                raise ValueError(f"Invalid or reordered sample at log row {index}")
            last = sample[0]
        start, end = pair
        if any(abs(b - a) >= 2**31 for a, b in zip(start[1:], end[1:])):
            raise ValueError(f"Possible reset or wrap at log row {index}")
        result.append(["", "", "", *start[1:], *end[1:], f"log-{digest}-row-{index}"])
    if not result:
        raise ValueError("No complete F09 intervals")
    return result


if __name__ == "__main__":
    from scale_review import RAW_FIELDS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        rows = intervals(args.log.read_bytes())
        with args.destination.open("x", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(RAW_FIELDS)
            writer.writerows(rows)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(f"{len(rows)} intervals. Supply independent axis, phase and signed travel before review.")
