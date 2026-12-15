"""Build the device index from E07. Run without flags to verify the checked-in copy."""
from collections import defaultdict
from pathlib import Path
import csv
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
NAMES = {
    "A1": "Mesa 7I95T", "A2": "Mesa SPINX1A", "A3": "Mesa 7I73",
    "SB1": "Cycle Start · green", "SB2": "Cycle Pause · red",
    "PS1": "5 V logic supply", "X5": "5 V wheel bus", "0L": "Logic return",
    "PS2": "24 V field supply", "X24": "24 V field bus and commons",
    "HW1": "X handwheel", "HW2": "Y handwheel", "HW3": "Z handwheel",
    "SW1": "Rapid selector", "SW2": "Jog selector",
    "RV1": "Feed override", "RV2": "Spindle override",
    "D1": "X drive", "D2": "Y drive", "D3": "Z drive",
    "VFD": "Spindle drive", "K1": "Spindle run interface",
    "K3": "Machining coolant", "FIELD": "Field contacts and probes",
    "POWER": "Power and bonding", "STOP": "Stop and reset",
}


def group(endpoint):
    tag = endpoint.split()[0]
    if tag in ("0F", "+24F", "X24A/B"):
        return "X24"
    return tag if tag in NAMES else None


def key(row):
    return re.sub(r"\d+", lambda m: m[0].zfill(5), row[0])


def build():
    with (ROOT / "paths.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))[1:]
    data = defaultdict(list)
    for sheet, path, a, via, b, state in rows:
        a, via, b = (" ".join(x.split()) for x in (a, via, b))
        # Repeat connector names so both terminals are searchable.
        def expand(value):
            return re.sub(r"(TB\d+\.)((?:\d+)\(-\) / )(\d+\(\+\))", r"\1\2\1\3", value)
        a, b = expand(a), expand(b)

        def add(tag, pin, peer, purpose=via, suffix="", status=state):
            data[tag].append((pin, peer, purpose, sheet, path + suffix, status))

        if path in ("I10", "I11"):
            tag = via.split()[0]
            add("X24", a, tag + " C", suffix="a")
            add(tag, "C · green", a, suffix="a")
            add(tag, "NO · yellow", b, suffix="b")
            add("A1", b, tag + " NO", suffix="b")
            data[tag].append(("NC · white", "Unused", "Isolate separately", sheet, "—", "HOLD"))
            continue
        if path in ("SB1L", "SB2L"):
            for lead in (a, b):
                add(group(lead), lead, "Unassigned", "Ring lead · isolated")
            continue
        if sheet == "E01":
            add("POWER", a, b)
            if path in ("AC4", "AC5"):
                add(b.split()[0], "Supply input TBD", a)
            if path == "AC3":
                add("VFD", b, a)
        if sheet == "E03" and path.startswith("ST"):
            add("STOP", a, b)
        if path in ("AC7", "O05"):
            add("K3", "Contact TBD" if path == "AC7" else "Coil interface TBD", a + " / " + b)
        if re.fullmatch(r"I\d\d", path) and path != "I15":
            add("FIELD", via, a + " / " + b, "Trace both sides")
        contact = via.endswith((" NO", " NC")) and state == "Proposed"
        for local, other, side in ((a, b, "a"), (b, a, "b")):
            tag = group(local)
            if tag:
                add(tag, local, other, suffix=side if contact else "")
        if path in ("L02", "L04"):
            add("0L", "0L", a + " / " + b)
        if not any(r[4] in (path, path+"a", path+"b") for items in data.values() for r in items):
            raise ValueError("Unindexed path " + path)

    rev = ET.parse(ROOT / "qet/3040.qet").find("diagram").get("indexrev")
    lines = [f"# 3040 wiring legend · Review {rev}", "",
             f"{len(rows)} scheduled paths · [QElectroTech](qet/3040.qet) · [E07 schedule](connections.md) · [BOM](../panel-selections.md)", "",
             "Search a terminal such as **TB6.16** or follow a device link. Match the sheet and path at both ends. A contact splits a path into **a** before and **b** after the contact. The opposite endpoint can be beyond a switch, fuse or interface. A row does not imply a direct jumper.", "",
             "**HOLD** means unresolved or intentionally unused. Proposed routes are unverified. Trace only with hazardous energy isolated. Unlisted pins have no documented assignment here. Terminal numbers on distribution blocks await selection.", "",
             " · ".join(f"[{tag} {name}](#{tag.lower()})" for tag,name in NAMES.items()), ""]
    notes = {
        "X5": "F3 wheel branch only. Three pairs for HW1–3 and one spare. Keep A1 and A2 on their own PS1 branches.",
        "A1": "L07 summarizes C1.7 and C1.8. Repeated references to TB4.13 and TB4.18 require a reviewed breakout. O04 and I15 are spare.",
        "X24": "X24A/B share the field domain. +24F and 0F are separate rails. Do not infer a logic return bond.",
        "K3": "M8 requests flood and M9 clears it. AC7 is a load reference only. Verify pump supply type and motor rating. AC6 spindle water circulation stays manual.",
        "A3": "P2.7–10 need external bias before using reserved throws. AVDD is the analog reference.",
    }
    for tag,name in NAMES.items():
        lines += [f"## {tag}", "", f"**{name}**", ""]
        if tag in notes:
            lines += [notes[tag], ""]
        if tag in ("SB1", "SB2"):
            lines += ["Harness colors from listing only. Verify actual contact continuity and LED polarity. Red and black are separate leads.", ""]
        lines += ["| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |",
                  "|---|---|---|---|---|---|"]
        if not data[tag]:
            raise ValueError(tag)
        for row in sorted(data[tag], key=key):
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")
    lines += ["Generated from E07. Run `python docs/hardware/schematics/legend.py --write` after changes, then run `python docs/hardware/schematics/qet/check.py`.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    file = ROOT / "legend.md"
    result = build()
    if sys.argv[1:] == ["--write"]:
        file.write_bytes(result.encode("utf8"))
    elif file.read_text(encoding="utf8") != result:
        raise SystemExit("Stale wiring legend. Run legend.py --write")
    print("Wiring legend matches E07")
