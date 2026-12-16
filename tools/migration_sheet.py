"""Build the review-only migration worksheet from the electrical drawing paths."""
import argparse
from collections import Counter
import csv
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware/schematics"

# Sheet, exact drawing IDs, planned disposition, survey, evidence needed.
GROUPS = [
    ("E01", "AC1 AC1N", "Trace", "F01", "Existing inlet and filter leads, main protection undecided"),
    ("E01", "AC0 AC0N AC4 AC4N AC5 AC5N AC2 AC2N", "New", "F01 F02", "Filtered distribution and three supply branches"),
    ("E01", "AC3 AC3N", "Conditional", "F01 F05", "Shared versus independent VFD circuit undecided"),
    ("E01B", "PE1 PE2 PE3 PE4 PE5 PE6 PE7 PE8 PE9", "Trace", "F01", "Account for every bond, no retirement by inference"),
    ("E01B", "AC6 AC7", "Trace", "F05", "Independent manual pumps, actual supplies unknown"),
    ("E02", "L01 L02 L03 L04 L05 L06 F01 F02 F03 F04", "New", "F02", "Control feeds and returns, verify protection and capacity"),
    ("E02", "L07", "Reference", "F07", "Already represented by C1 on E06C"),
    ("E02B", "DV1 DV2 DVXP DVXR DVYP DVYR DVZP DVZR", "Conditional", "F02 F03", "XDRV topology depends on actual drive supply"),
    ("E03", "ST1 ST2 ST3", "Trace", "F06", "Retain stop and reset chain for independent review"),
    ("E03", "I09 C09", "New", "F06", "Status interface only"),
    ("E03", "I17 I16 C17", "Conditional", "F03 F06", "Confirm fault and ready interfaces"),
    ("E04", "M01 M02 M03 M04 M05 M06 VX VY VZ", "New", "F03 F07", "Replacement control harness to retained drives"),
    ("E04", "O01 O02 O03", "Conditional", "F03", "Enable interface unresolved"),
    ("E04B", " ".join(f"LS{a}.{n}" for a in "XYZ" for n in range(1, 5)),
     "New", "F09", "New mating harness, retain scale leads subject to verification"),
    ("E05A", "S01 S02 S03 O00a O00b A01 A02 A03", "New", "F05 F07", "Converter interface, check VFD terminal roles"),
    ("E05B", "R01 R02 I14 C15", "Conditional", "F05", "Run and fault interfaces pending drive survey"),
    ("E05B", "R03 R04 I15 O04 O05", "Unused", "F05", "Unallocated, no reverse or pump control"),
    ("E06A", "I01 I03 I05", "Reuse candidate", "F06", "Positive switch field legs only, confirm each core"),
    ("E06A", "C01 C03 C05", "New", "F06", "Mesa input pair returns"),
    ("E06A", "I00 I02 I04 I06 I07 C07", "Unused", "F06", "No negative or separate home switches"),
    ("E06B", "I08", "Unused", "F06", "No separate Z home switch"),
    ("E06B", "I10 I11 C11", "New", "F08", "Cabinet Start and Pause contacts"),
    ("E06B", "SB1L SB2L", "Conditional", "F08", "Ring indication and load unresolved"),
    ("E06B", "I12 I13 C13", "Conditional", "F06", "Purchased devices / IF12 and IF13 pending"),
    ("E06C", " ".join(f"C1.{n}" for n in range(1, 9)), "New", "F07", "One powered panel cable"),
]
for sheet, ids, count, note in (
    ("E06D", (0, 1, 2), 4, "Three fixed handwheels"),
    ("E06E", (5, 6), 7, "Selector common and six positions"),
    ("E06F", (3, 4), 3, "Feed and spindle override pots"),
):
    start = 0 if sheet == "E06E" else 1
    GROUPS.append((sheet, " ".join(f"P{i:02}.{n}" for i in ids for n in range(start, start + count)),
                   "New", "F08", note))


def build():
    plan = {}
    for sheet, paths, kind, survey, note in GROUPS:
        for path in paths.split():
            key = sheet, path
            if key in plan:
                raise ValueError(f"Repeated migration assignment {key}")
            plan[key] = kind, survey, note
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    counts = Counter()
    with (ROOT / "paths.csv").open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        writer.writerow(rows.fieldnames + ["Plan", "Survey", "Scope", "Existing cable/core",
                                             "Evidence ID", "Reviewer decision"])
        for row in rows:
            key = row["Sheet"], row["Path"]
            if key not in plan:
                raise ValueError(f"Unmapped or duplicated drawing path {key}")
            assignment = plan.pop(key)
            counts[assignment[0]] += 1
            writer.writerow([*row.values(), *assignment, "?", "?", "?"])
    if plan:
        raise ValueError(f"Missing drawing paths {list(plan)}")
    print(dict(counts))
    return out.getvalue().encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write a new blank worksheet")
    args = parser.parse_args()
    data = build()
    if args.output:
        with args.output.open("xb") as target:
            target.write(data)
    elif (ROOT / "migration.csv").read_text(encoding="utf-8") != data.decode("utf-8"):
        raise SystemExit("Migration worksheet differs from the drawing paths")
