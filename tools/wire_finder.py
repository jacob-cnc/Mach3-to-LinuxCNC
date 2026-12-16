"""Build a standalone searchable path index from the controlled wire schedule."""
import argparse
import csv
import json
from hashlib import sha256
import sys
from collections import defaultdict
from html import escape
from io import StringIO
import xml.etree.ElementTree as ET

from wire_ends import ROOT, build, rows

sys.path.insert(0, str(ROOT))
from legend import diagnostic_index, diagnostic_paths, feedback_index, scale_index


# Review questions only. The QET schedule remains authoritative for path state.
HOLD_GROUPS = {
    "Cabinet and axes": [
        ("AC1 AC1N AC0 AC0N AC4 AC4N AC5 AC5N AC2 AC2N",
         "Review incoming supply, filter, disconnect and breaker allocation for the three supplies."),
        ("PE1 PE2 PE3 PE4 PE5 PE6 PE8",
         "Record the protective bonding review for the enclosure, supplies and machine."),
        ("DV1 DV2 DVXP DVXR DVYP DVYR DVZP DVZR",
         "Confirm drive supply, distribution capacity, branch protection and individual returns."),
        ("ST1 ST2 ST3",
         "Document the independent stop and reset review, including spindle energy."),
        ("O01 O02 O03",
         "Resolve whether the drive enable interfaces are used. The draft reserves all three."),
    ],
    "Spindle": [
        ("AC3 AC3N PE7 PE9", "Resolve shared versus separate supply and verify VFD and spindle bonding."),
        ("R01 R02 I14", "Verify isolated run and fault interfaces against the actual VFD settings."),
    ],
    "Manual pumps": [
        ("AC6 AC7", "Record the existing supply and manual switching. Neither pump uses Mesa I/O."),
    ],
    "Future panel": [
        ("L07 C1.7 C1.8", "Review as one panel power route. L07 summarizes the two C1 branches."),
        ("P00.3 P01.3 P02.3", "Confirm wheel supply requirements and pinouts before fitting the panel."),
    ],
    "Optional interfaces": [
        ("I16", "Determine whether the drives provide compatible aggregate fault status."),
        ("SB1L SB2L", "Confirm lamp current and indication. Button contacts have separate paths."),
        ("I12 I13 C13", "XPR 1 red COM and 2 black signal to IF12 only. WP500 3 V cell. XPR 3 yellow and 4 green to IF13. Park 5 red and 6 black separately for overtravel. No direct field supply to sensors."),
    ],
    "Unused or reserved": [
        ("I00 I02 I04 I06 I07 I08 C07", "Unfitted switches and unused return. No wire planned."),
        ("R03 R04 I15 O04 O05", "Unallocated direction contacts or spare I/O. No wire planned."),
        ("P05.5 P05.6 P06.5 P06.6", "Reserved selector positions. No active function assigned."),
    ],
}


def classify_holds(paths):
    result = {}
    for group, entries in HOLD_GROUPS.items():
        for keys, note in entries:
            for key in keys.split():
                if key in result:
                    raise ValueError(f"Duplicate HOLD classification for {key}")
                result[key] = (group, note)
    held = [path for _, path, *_, state in paths if state == "HOLD"]
    if sorted(result) != sorted(held):
        raise ValueError(f"Review changed HOLD paths: {set(result) ^ set(held)}")
    return result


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

    def point(end, html=True):
        label = escape(end["Review point"])
        endpoint = " ".join(end["Drawing endpoint"].split())
        if not html:
            via = f" via {end['Through cable']} · {endpoint}" if endpoint != end["Review point"] else ""
            return end["Review point"] + via
        if endpoint != end["Review point"]:
            label += "<small>via " + escape(end["Through cable"] + " · " + endpoint) + "</small>"
        return label

    cards = []
    sheets = set()
    paths = [tuple(row.values()) for row in rows(ROOT / "paths.csv")]
    holds = classify_holds(paths)
    lookup, traces, details = {}, {}, {}
    feedback = {}
    diagnostic_index(paths, (ROOT.parent / "io-register.md").read_text(encoding="utf8"), lookup, traces)
    related = diagnostic_paths(traces)
    scale_index(paths, lookup)
    feedback_index(paths)  # Validate all 15 HAL routes before advertising them.
    motion = {}
    for sid, (role, keys) in traces.items():
        axis, _, command = role.partition("-")
        if axis in ("x", "y", "z") and command in ("step", "dir"):
            motion[sid] = (f"Command {axis}-pos-cmd · PID velocity {axis}-pid-out · "
                           f"Pulse estimate {axis}-pulse-estimate")
            for key in keys:
                lookup[key].append(motion[sid])
    if set(motion) != {f"M{i:02}" for i in range(1, 7)}:
        raise ValueError("Expected XYZ step and direction pairs")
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
        if path in lookup:
            trace = [f"{sheet} {path} · {state} · {' '.join(function.split())}"]
            trace.extend(f"{n}   {point(pair['A'], False)} ↔ {point(pair['B'], False)}"
                         for n, pair in wires.items())
            if not wires:
                trace.append(f"No wire ID   {a} ↔ {b}")
            details[path] = "\n".join(trace + sorted(notes))
            if sheet == "E04B":
                feedback[path] = state + " · " + "\n".join(trace[1:] + sorted(notes))
        body = "".join(f'<div class="leg"><code>{n}</code><span>{x}</span><span>{y}</span></div>'
                       for n, x, y in lines)
        warning = "".join(f'<strong>{escape(note)}</strong>' for note in sorted(notes))
        signals = "".join(f'<small>{escape(line)}</small>' for line in lookup.get(path, ()))
        extra = ""
        if path in related:
            ids = " ".join(related[path])
            extra = f' data-signals="{escape(ids)}"'
            if sheet == "E04B":
                signals += f"<small>Feedback shown with {escape(ids)} in Diagnostics</small>"
        if path in holds:
            group, note = holds[path]
            extra += f' data-group="{escape(group)}"'
            warning += f"<small>{escape(group)} · {escape(note)}</small>"
        cards.append(f'<article{extra} data-sheet="{escape(sheet)}" data-state="{escape(state)}">'
                     f'<header><b>{escape(path)}</b> {escape(sheet)} <em>{escape(state)}</em></header>'
                     f'<section>{signals}<div class="function">{escape(function)}</div>{body}{warning}</section></article>')
    if ends:
        raise ValueError("Unmapped paths")
    template = (ROOT / "finder.template").read_text(encoding="utf8")
    options = "".join(f"<option>{escape(s)}</option>" for s in sorted(sheets))
    signals = {}
    for sid, (role, keys) in traces.items():
        parts = [details[key] for key in keys]
        if sid in motion:
            axis = role[0]
            parts.append(motion[sid])
            # scale_index validates the four E04B endpoints before rendering.
            parts.append(f"E04B feedback · {axis}-scale-counts → {axis}-pos-fb · DE9 5–9 unused")
            parts.extend(feedback[f"LS{axis.upper()}.{pin}"] for pin in range(1, 5))
        signals[sid] = dict(signal=role, text="\n".join(parts))
    data = json.dumps(dict(revision=revision, signals=signals), ensure_ascii=False, indent=2)
    groups = "".join(f'<option value="{escape(group)}">{escape(group)} ({sum(len(k.split()) for k, _ in entries)})</option>'
                     for group, entries in HOLD_GROUPS.items())
    choices = "".join(f'<option value="{sid}">{sid} · {escape(role)}</option>'
                      for sid, (role, _) in sorted(traces.items()))
    template = template.replace("@GROUPS@", groups).replace("@SIGNALS@", choices)
    digest = sha256((data + "\n").encode()).hexdigest()
    template = template.replace("@TRACE_HASH@", digest)
    return data + "\n", template.replace("@REV@", escape(revision)).replace("@SHEETS@", options).replace(
        "@CARDS@", "\n".join(cards))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data, html = render()
    for name, output in (("finder.html", html), ("diagnostic-wiring.json", data)):
        target = ROOT / name
        if args.write:
            target.write_bytes(output.encode())
        elif not target.exists() or target.read_text(encoding="utf8") != output:
            raise SystemExit(f"Stale {name}. Run tools/wire_finder.py --write")
    print("Wiring finder and diagnostic traces match QET schedule")
