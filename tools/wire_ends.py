"""Reconcile proposed QET wire ends with equipment tags and breakout landings."""
import argparse
import csv
from io import StringIO
from pathlib import Path
import re

from conductor_review import ROOT, schedule


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def build():
    tags = {tag for r in rows(ROOT.parent / "exceptions.csv") for tag in r["tags"].split()}
    ribbons = {}
    for r in rows(ROOT / "ribbons.csv"):
        if r["state"] == "Proposed":
            key = r["sheet"], r["path"]
            if key in ribbons:
                raise ValueError(f"Duplicate ribbon path {key}")
            ribbons[key] = r
    mapping = {r["Path"]: r["Plan"] for r in rows(ROOT / "migration.csv")}
    contacts = {"Healthy": "STOP", "Optional": "FIELD", "X+": "FIELD",
                "Y+": "FIELD", "Z+": "FIELD"}
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Sheet", "Path", "Drawing ID", "Side", "BOM tag", "Review point",
                     "Through cable", "Drawing endpoint", "Plan", "Access review"])
    for _, sheet, path, number, left, function, right in schedule().values():
        for side, drawn in (("A", left), ("B", right)):
            point = " ".join(drawn.split())
            tag = point.split()[0]
            tag = contacts.get(tag, tag)
            cable = ""
            access = "Check label and terminal clearance"
            if point.startswith("A3 P"):
                r = ribbons.pop((sheet, path))
                socket = r["socket"]
                terminal = r["expected_terminal"]
                cable = r["cable"]
                if (point != f"A3 {socket} {r['signal']}" or
                        not function.startswith(f"{terminal} / {cable} /")):
                    raise ValueError(f"Breakout mismatch {path}")
                tag = terminal.split(".")[0]
                point = terminal
                access = "Check screw access and ribbon key"
            elif path.startswith("C1."):
                cable = "C1"
                access = ("Shared TB4.13 return, breakout unresolved" if point.startswith("A1 TB4.13 ")
                          else "Check plug release and cable clearance")
            elif path.startswith("LS"):
                cable = "DE9-" + path[2]
                access = "Check mating face and backshell clearance"
            elif tag in ("F1", "F2", "F3", "F4A", "F4B"):
                access = "Check inline holder service clearance"
            if tag not in tags or (cable and cable not in tags):
                raise ValueError(f"Missing BOM entry for {number} {tag} {cable}")
            writer.writerow([sheet, path, number, side, tag, point, cable, drawn,
                             mapping[path], access])
    if ribbons:
        raise ValueError(f"Unused proposed breakout paths {list(ribbons)}")
    return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    text = build()
    if args.output:
        with args.output.open("x", encoding="utf8", newline="") as f:
            f.write(text)
    elif (ROOT / "wire-ends.csv").read_text(encoding="utf8") != text:
        raise SystemExit("Wire end schedule differs from source documents")
    print(f"{len(text.splitlines()) - 1} proposed drawing ends matched")
