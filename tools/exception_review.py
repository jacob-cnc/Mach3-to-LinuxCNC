"""Cross-check the planning ledger and total only documented pack quotes."""
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware"


def review(stream, legend):
    required = set(re.findall(r"^## (\S+)\s*$", legend, re.M))
    if not required:
        raise ValueError("No equipment headings in legend")
    seen, priced, open_rows = set(), {}, []
    reader = csv.DictReader(stream)
    if reader.fieldnames != "tags item decision qty pack pack_usd source review".split():
        raise ValueError("Unexpected exceptions.csv header")
    for row in reader:
        if None in row or None in row.values() or not all(
                row[k].strip() for k in ("tags", "item", "source", "review")):
            raise ValueError(f"Incomplete row {reader.line_num}")
        for tag in row["tags"].split():
            if tag in seen:
                raise ValueError(f"Repeated tag {tag}")
            seen.add(tag)
        if row["decision"] not in ("retain", "adapt", "replace", "investigate"):
            raise ValueError(f"Unknown decision at row {reader.line_num}")
        for key in ("qty", "pack"):
            if row[key] and not re.fullmatch(r"[1-9][0-9]*", row[key]):
                raise ValueError(f"Invalid {key} at row {reader.line_num}")
        if not row["pack_usd"] and not row["pack"]:
            open_rows.append(row["tags"])
            continue
        if not row["qty"] or not row["pack"] or not re.fullmatch(r"[0-9]+\.[0-9]{2}", row["pack_usd"]):
            raise ValueError(f"Incomplete pack quote at row {reader.line_num}")
        qty, pack = int(row["qty"]), int(row["pack"])
        packs = (qty + pack - 1) // pack
        priced[row["tags"]] = dict(packs=packs, surplus=packs * pack - qty,
                                   cents=packs * int(row["pack_usd"].replace(".", "")))
    if required - seen:
        raise ValueError(f"Missing legend tags {sorted(required - seen)}")
    return dict(legend_tags=len(required), quoted=priced, unpriced=open_rows,
                quoted_subtotal_cents=sum(r["cents"] for r in priced.values()))


if __name__ == "__main__":
    with (ROOT / "exceptions.csv").open(encoding="utf-8-sig", newline="") as stream:
        print(json.dumps(review(stream, (ROOT / "schematics/legend.md").read_text(encoding="utf8")),
                         indent=2))
