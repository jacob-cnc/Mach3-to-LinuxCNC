"""Build a standalone searchable path index from the controlled wire schedule."""
import argparse
import csv
import sys
from collections import defaultdict
from html import escape
from io import StringIO
import xml.etree.ElementTree as ET

from wire_ends import ROOT, build, rows

sys.path.insert(0, str(ROOT))
from legend import diagnostic_index, scale_index


def render():
    revision = ET.parse(ROOT / "qet/3040.qet").getroot().get("title").split()[-4]
    ends = defaultdict(dict)
    schedule = build()
    if schedule != (ROOT / "wire-ends.csv").read_text(encoding="utf8"):
        raise ValueError("Update the wire end schedule first")
    for end in csv.DictReader(StringIO(schedule)):
        wire = ends[end["Sheet"], end["Path"]].setdefault(end["Drawing ID"], {})
        side = end["Side"]
        if side in wire:
            raise ValueError("Duplicate wire end")
        wire[side] = end

    def point(end):
        label = escape(end["Review point"])
        endpoint = " ".join(end["Drawing endpoint"].split())
        if endpoint != end["Review point"]:
            label += "<small>via " + escape(end["Through cable"] + " · " + endpoint) + "</small>"
        return label

    cards = []
    sheets = set()
    paths = [tuple(row.values()) for row in rows(ROOT / "paths.csv")]
    lookup = {}
    diagnostic_index(paths, (ROOT.parent / "io-register.md").read_text(encoding="utf8"), lookup)
    scale_index(paths, lookup)
    for sheet, path, a, function, b, state in paths:
        sheets.add(sheet)
        wires = ends.pop((sheet, path), {})
        if bool(wires) != (state == "Proposed"):
            raise ValueError(f"State mismatch {path}")
        lines = []
        notes = set()
        for number, pair in wires.items():
            lines.append((escape(number), point(pair["A"]), point(pair["B"])))
            for end in pair.values():
                if "unresolved" in end["Access review"]:
                    notes.add(end["Access review"])
        if not wires:
            lines.append(("No wire ID", escape(a), escape(b)))
        body = "".join(f'<div class="leg"><code>{n}</code><span>{x}</span><span>{y}</span></div>'
                       for n, x, y in lines)
        warning = "".join(f'<strong>{escape(note)}</strong>' for note in sorted(notes))
        signals = "".join(f'<small>{escape(line)}</small>' for line in lookup.get(path, ()))
        cards.append(f'<article data-sheet="{escape(sheet)}" data-state="{escape(state)}">'
                     f'<header><b>{escape(path)}</b> {escape(sheet)} <em>{escape(state)}</em></header>'
                     f'<section>{signals}<div class="function">{escape(function)}</div>{body}{warning}</section></article>')
    if ends:
        raise ValueError("Unmapped paths")
    template = (ROOT / "finder.template").read_text(encoding="utf8")
    options = "".join(f"<option>{escape(s)}</option>" for s in sorted(sheets))
    return template.replace("@REV@", escape(revision)).replace("@SHEETS@", options).replace(
        "@CARDS@", "\n".join(cards))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    target = ROOT / "finder.html"
    output = render()
    if args.write:
        target.write_bytes(output.encode())
    elif target.read_text(encoding="utf8") != output:
        raise SystemExit("Stale finder.html. Run tools/wire_finder.py --write")
    print("Wiring finder matches QET schedule")
