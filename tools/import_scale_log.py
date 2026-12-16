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
        axis = phase = ""
        if isinstance(pair, dict):
            label = pair.get("label")
            if (set(pair) != {"label", "samples"} or not isinstance(label, list)
                    or len(label) != 2 or label[0] not in tuple("XYZ")
                    or label[1] not in ("rest", "positive", "negative")):
                raise ValueError(f"Invalid F09 label at log row {index}")
            axis, phase = label
            pair = pair["samples"]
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
        result.append([axis, phase, "", *start[1:], *end[1:], f"log-{digest}-row-{index}"])
    if not result:
        raise ValueError("No complete F09 intervals")
    return result


def coverage(rows):
    """Report label coverage without choosing between observations or inferring travel."""
    lines = {(a, p): [] for a in "XYZ" for p in ("rest", "positive", "negative")}
    unlabeled = []
    for number, row in enumerate(rows, 2):  # first CSV line is the header
        lines.get(tuple(row[:2]), unlabeled).append(number)
    missing = [f"{a} {p}" for (a, p), hits in lines.items() if not hits]
    yield f"F09 labels present {len(lines) - len(missing)}/{len(lines)}"
    if missing:
        yield "Missing labels: " + ", ".join(missing)
    for (axis, phase), hits in lines.items():
        if len(hits) > 1:
            yield f"Repeated {axis} {phase} at CSV lines " + ", ".join(map(str, hits))
    if unlabeled:
        yield "Unlabeled CSV lines " + ", ".join(map(str, unlabeled))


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
    for message in coverage(rows):
        print(message)
    print(f"{len(rows)} intervals. Check labels and supply missing fields from independent notes before review.")
