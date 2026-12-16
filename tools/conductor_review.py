"""Generate a private conductor survey from the reviewed QET and E07 schedule."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware/schematics"
FIXED = ("drawing_sha256", "sheet", "path", "conductor", "drawn_a", "function", "drawn_b")
FIELD = ("cable_id", "core_id", "observed_a", "observed_b", "shared_common", "finding",
         "evidence_id", "notes")


def schedule(root=ROOT):
    drawing = (root / "qet/3040.qet").read_bytes()
    digest = sha256(drawing).hexdigest()
    wires = Counter((page.get("title").split()[0], wire.get("num"))
                    for page in ET.fromstring(drawing).findall("diagram")
                    for wire in page.findall("conductors/conductor"))
    rows = {}
    with (root / "paths.csv").open(encoding="utf-8-sig", newline="") as stream:
        for sheet, path, a, desc, b, state in list(csv.reader(stream))[1:]:
            if state == "HOLD":
                continue
            if state != "Proposed":
                raise ValueError(f"Unknown state for {path}")
            legs = [(path, a, b)]
            if "inline fuse" in desc or desc.endswith((" NO", " NC")):
                legs = [(path + "a", a, desc + " (A side)"),
                        (path + "b", desc + " (B side)", b)]
            for number, left, right in legs:
                if number in rows:
                    raise ValueError(f"Repeated conductor {number}")
                rows[number] = (digest, sheet, path, number, left, desc, right)
    if not rows or wires != Counter((r[1], r[3]) for r in rows.values()):
        raise ValueError("QET and E07 conductor IDs differ")
    return rows


def template(path, rows):
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIXED + FIELD)
        for row in rows.values():
            writer.writerow(row + ("?",) * len(FIELD))


def audit(path, rows):
    pending = dict(rows)
    counts = Counter()
    cores = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIXED + FIELD):
            raise ValueError("Unexpected worksheet columns")
        for row in reader:
            number = row["conductor"]
            if None in row or None in row.values() or pending.pop(number, None) != tuple(
                    row[k] for k in FIXED):
                raise ValueError(f"Unexpected, changed or repeated row {number}")
            fields = {k: row[k].strip() for k in FIELD}
            finding = fields["finding"]
            if finding not in ("?", "match", "difference"):
                raise ValueError(f"Invalid finding for {number}")
            known = {k for k, v in fields.items() if v not in ("", "?")}
            if finding == "match" and not set(FIELD[:-1]) <= known:
                raise ValueError(f"Incomplete match for {number}")
            if finding == "difference" and not {"notes", "evidence_id"} <= known:
                raise ValueError(f"Document the difference for {number}")
            if {"cable_id", "core_id"} <= known:
                key = tuple(fields[k].casefold() for k in ("cable_id", "core_id"))
                if key in cores:
                    raise ValueError(f"Same cable core on {cores[key]} and {number}")
                cores[key] = number
            counts[finding] += 1
    if pending:
        raise ValueError(f"Missing conductor {next(iter(pending))}")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worksheet", type=Path)
    parser.add_argument("--template", action="store_true")
    args = parser.parse_args()
    try:
        rows = schedule()
        if args.template:
            template(args.worksheet, rows)
        counts = audit(args.worksheet, rows)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f"{len(rows)} drawn conductors, {counts['?']} open, "
          f"{counts['difference']} differences, {counts['match']} reported matches. Review only.")
    raise SystemExit(int(not args.template and counts["match"] != len(rows)))
