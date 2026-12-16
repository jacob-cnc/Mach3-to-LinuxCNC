"""Generate and compare private C2/C3 observations against the wiring legend."""
import argparse
import csv
from io import StringIO
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware/schematics"
FIELDS = ("cable", "socket", "signal", "expected_terminal", "field_use", "sheet",
          "path", "state", "observed_terminals", "evidence_id")


def routes(legend):
    rows = {}
    for line in legend.splitlines():
        if not line.startswith(("| XT1.", "| XT2.")):
            continue
        terminal, other, use, sheet, path, state = (
            c.strip() for c in line.strip("|").split("|"))
        match = re.fullmatch(r"XT([12])\.(\d+)", terminal)
        if not match:
            raise ValueError(f"Unexpected terminal {terminal}")
        group, pin = map(int, match.groups())
        cable, socket = f"C{group+1}", f"P{group}.{pin}"
        prefix = f"{cable} → A3 {socket} "
        if not other.startswith(prefix) or (group, pin) in rows:
            raise ValueError(f"Ambiguous or crossed reference {terminal}")
        rows[group, pin] = (cable, socket, other[len(prefix):], terminal, use, sheet, path, state)
    if set(rows) != {(g, p) for g, n in ((1, 40), (2, 34)) for p in range(1, n+1)}:
        raise ValueError("Expected all 40 XT1 and 34 XT2 terminals exactly once")
    return [rows[k] for k in sorted(rows)]


def template(rows):
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    for row in rows:
        writer.writerow((*row, "", ""))
    return stream.getvalue()


def review(stream, rows):
    reader = csv.reader(stream, strict=True)
    if next(reader, []) != list(FIELDS):
        raise ValueError("Unexpected ribbon worksheet header")
    expected = {r[1]: r for r in rows}
    issues = []
    for row in reader:
        if len(row) != len(FIELDS) or tuple(row[:8]) != expected.pop(row[1], None):
            raise ValueError(f"Repeated, unknown or changed route at line {reader.line_num}")
        observed, evidence = row[-2:]
        if not observed.strip() or not evidence.strip():
            issues.append(f"{row[0]} {row[1]} incomplete observation or evidence")
        elif observed.strip() != row[3]:
            issues.append(f"{row[0]} {row[1]} expected {row[3]}, observed {observed}")
    if expected:
        raise ValueError(f"Missing sockets {sorted(expected)}")
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path)
    parser.add_argument("--generate", type=Path, help="create a new blank template")
    args = parser.parse_args()
    try:
        rows = routes((ROOT / "legend.md").read_text(encoding="utf8"))
        if args.generate:
            with args.generate.open("x", encoding="utf8", newline="") as out:
                out.write(template(rows))
        elif (ROOT / "ribbons.csv").read_text(encoding="utf8") != template(rows):
            raise ValueError("Checked-in template differs from the wiring legend")
        print("74 design references matched. C1 excluded. Field holds unchanged.")
        if args.observations:
            with args.observations.open(encoding="utf-8-sig", newline="") as stream:
                issues = review(stream, rows)
            if issues:
                print("\n".join(issues))
                raise SystemExit(1)
            print("74 reported mappings agree. Evidence IDs require independent review.")
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
