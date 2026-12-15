"""P9 offline reduction of independent linear readings. No controller access."""
import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import io
from itertools import product
import json
from pathlib import Path

FIELDS = "run condition axis station approach repeat unit target reading instrument evidence".split()
RUNS = ("initial", "restart")
STATES = ("cold", "warm")
STATIONS = ("near", "middle", "far")
MM = Fraction(127, 5)


def groups():
    for run, state, axis in product(RUNS, STATES, "XYZ"):
        yield run, state, axis, "home", "reference"
        for station, direction in product(STATIONS, ("positive", "negative")):
            yield run, state, axis, station, direction


def template(stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    for group in groups():
        for repeat in range(1, 6):
            writer.writerow((*group, repeat, "", "", "", "", ""))


def length(value):
    return {"in": str(value), "mm": str(value * MM)}


def reduce_sheet(data):
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if next(rows, None) != FIELDS:
        raise ValueError("Unexpected header")
    readings = {key: {} for key in groups()}
    targets = {}
    for line, row in enumerate(rows, 2):
        if len(row) != len(FIELDS):
            raise ValueError(f"Row {line} has the wrong field count")
        key = tuple(row[:5])
        if key not in readings or not all(cell.strip() for cell in row):
            raise ValueError(f"Unknown group or incomplete row {line}")
        _, _, axis, station, _ = key
        repeat, unit, target, measured, _, _ = row[5:]
        if unit not in ("in", "mm") or repeat not in ("1", "2", "3", "4", "5"):
            raise ValueError(f"Invalid unit or repeat at row {line}")
        if repeat in readings[key]:
            raise ValueError(f"Duplicate reading at row {line}")
        divisor = MM if unit == "mm" else 1
        try:
            nominal, observed = Fraction(target) / divisor, Fraction(measured) / divisor
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError(f"Invalid length at row {line}") from exc
        if targets.setdefault((axis, station), nominal) != nominal:
            raise ValueError(f"Target changed at row {line}")
        readings[key][repeat] = observed - nominal

    means, summaries = {}, []
    for key, series in readings.items():
        if len(series) != 5:
            raise ValueError(f"Incomplete group {key}")
        values = series.values()
        means[key] = sum(values) / len(series)
        summaries.append(dict(zip(FIELDS[:5], key), mean_error=length(means[key]),
                              spread=length(max(values) - min(values)),
                              max_abs_error=length(max(map(abs, values)))))
    for axis in "XYZ":
        positions = [targets[axis, station] for station in STATIONS]
        if len(set(positions)) != 3 or positions not in (sorted(positions), sorted(positions, reverse=True)):
            raise ValueError(f"Expected three ordered targets on {axis}")
    reversal, thermal, restart = [], [], []
    for key, mean in means.items():
        run, state, axis, station, direction = key
        labels = dict(zip(FIELDS[:5], key))
        if direction == "positive":
            delta = mean - means[run, state, axis, station, "negative"]
            reversal.append(dict(run=run, condition=state, axis=axis, station=station,
                                 signed=length(delta), absolute=length(abs(delta))))
        if state == "warm":
            thermal.append(dict(labels, warm_minus_cold=length(mean - means[run, "cold", *key[2:]])))
        if run == "restart":
            restart.append(dict(labels, restart_minus_initial=length(mean - means["initial", *key[1:]])))
    return dict(raw_sha256=hashlib.sha256(data).hexdigest(), acceptance="unassessed",
                groups=summaries, reversal=reversal, thermal=thermal, restart=restart)


def summary(report):
    """Render derived numbers only. No private job or instrument metadata."""
    def display(pair):
        with localcontext() as ctx:
            ctx.prec = 24
            def value(unit):
                f = Fraction(pair[unit])
                return f"{Decimal(f.numerator) / Decimal(f.denominator):.8f}"
            return value("in") + " / " + value("mm")

    lines = ["# Linear measurement review", "", "**Acceptance unassessed.** "
             "Each cell shows inches / millimeters rounded to eight decimal places.",
             "This formatting does not imply instrument precision.", "",
             "Raw SHA-256 `" + report["raw_sha256"] + "`", ""]
    for key, title, labels, metrics in (
        ("groups", "Five readings per group", FIELDS[:5],
         ["mean_error", "max_abs_error", "spread"]),
        ("reversal", "Positive minus negative approach means", FIELDS[:4],
         ["signed", "absolute"]),
        ("thermal", "Change after warmup", ["run", "axis", "station", "approach"],
         ["warm_minus_cold"]),
        ("restart", "Change after restart", FIELDS[1:5], ["restart_minus_initial"]),
    ):
        columns = labels + metrics
        lines.extend(["## " + title, "",
                      "| " + " | ".join(c.replace("_", " ").title() for c in columns) + " |",
                      "|" + " --- |" * len(columns)])
        for row in report[key]:
            cells = [row[c] for c in labels] + [display(row[c]) for c in metrics]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?")
    parser.add_argument("--template", type=Path)
    parser.add_argument("--markdown", type=Path, help="Write an additional human-readable report")
    args = parser.parse_args()
    if args.markdown and args.template:
        parser.error("Markdown requires completed readings")
    if bool(args.template) == bool(args.input):
        parser.error("Choose an input sheet or --template PATH")
    try:
        if args.template:
            with args.template.open("x", encoding="utf8", newline="") as out:
                template(out)
        else:
            report = reduce_sheet(args.input.read_bytes())
            if args.markdown:
                with args.markdown.open("x", encoding="utf8", newline="\n") as out:
                    out.write(summary(report))
            print(json.dumps(report, indent=2))
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
