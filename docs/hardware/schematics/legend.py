"""Build the device index from E07. Run without flags to verify the checked-in copy."""
from collections import defaultdict
from pathlib import Path
import csv
import power
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
NAMES = {
    **{tag: "Inline control fuse" for tag in power.FUSES.values()},
    **{tag: "DIN breaker provision" for tag in power.BREAKERS.values()},
    "A1": "Mesa 7I95T", "A2": "Mesa SPINX1A", "A3": "Mesa 7I73",
    "XT1": "40-pin breakout · C2", "XT2": "34-pin breakout · C3",
    "SB1": "Cycle Start · green", "SB2": "Cycle Pause · red",
    "PS1": "5 V logic supply", "X5": "5 V auxiliary bus",
    "PS2": "24 V field supply", "X24A": "Limits and homes", "X24B": "Field contacts and status",
    "PS3": "Drive supply candidate", "XDRV": "Drive bus",
    "EMI1": "Inlet filter", "XAC": "120 VAC distribution", "XPE": "Protective earth",
    "HW1": "X handwheel", "HW2": "Y handwheel", "HW3": "Z handwheel",
    "SW1": "Rapid selector", "SW2": "Jog selector",
    "RV1": "Feed override", "RV2": "Spindle override",
    "D1": "X drive", "D2": "Y drive", "D3": "Z drive",
    "VFD": "Spindle drive", "K1": "Spindle run interface",
    "PUMPS": "Manual pumps", "FIELD": "Field contacts and probes",
    "POWER": "Power and bonding", "STOP": "Stop and reset",
}


def group(endpoint):
    tag = endpoint.split()[0]
    return tag if tag in NAMES else None


def key(row):
    return re.sub(r"\d+", lambda m: m[0].zfill(5), row[0])


def build():
    with (ROOT / "paths.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))[1:]
    data = defaultdict(list)
    headers = {
        1: ("GND GND " + " ".join(f"KEY{i}" for i in range(16)) +
            " GND RES RES RES RES GND +5V RES GND +5V LCD11 LCD10 LCD9 LCD8 LCD0 LCD1 LCD2 LCD3 LCD4 LCD5 LCD6 LCD7").split(),
        2: "GND GND IN0 IN1 IN2 IN3 IN4 IN5 IN6 IN7 AVDD AVDD GND IN8 IN9 IN10 IN11 IN12 IN13 IN14 IN15 GND OUT0 GND OUT1 GND /COMM /FAULT 3.3V GND OD0 +5V OD1 +5V".split(),
    }
    used = set()
    for sheet, path, a, via, b, state in rows:
        a, via, b = (" ".join(x.split()) for x in (a, via, b))
        # Repeat connector names so both terminals are searchable.
        def expand(value):
            return re.sub(r"(TB\d+\.)((?:\d+)\(-\) / )(\d+\(\+\))", r"\1\2\1\3", value)
        a, b = expand(a), expand(b)

        def add(tag, pin, peer, purpose=via, suffix="", status=state):
            if path in ("I06", "I07", "I08"):
                status = "Reserved only · undocumented home"
            elif path in ("I00", "I01", "I02", "I03", "I04", "I05"):
                status = "Proposed · grouping and NC unverified"
            data[tag].append((pin, peer, purpose, sheet, path + suffix, status))

        match = re.fullmatch(r"A3 P([12])\.(\d+) (.+)", b)
        if match:
            h, n = map(int, match.groups()[:2])
            term = f"XT{h}.{n}"
            signal = headers[h][n-1]
            expected = signal
            if h == 1 and signal.startswith("KEY"):
                expected = "IN" + str(int(signal[3:]) + 8)
            if h == 2 and 14 <= n <= 19:
                expected = f"ENC{(n-14)//2}" + ("A" if n % 2 == 0 else "B")
            prefix = f"{term} / C{h+1} / "
            if term in used or not via.startswith(prefix) or match[3] != expected:
                raise ValueError((path, term, expected, via))
            used.add(term)
            add(f"XT{h}", term, f"C{h+1} → {b}", a + " · " + via[len(prefix):])
        if path in ("I10", "I11"):
            tag = via.split()[0]
            add(group(a), a, tag + " C", suffix="a")
            add(tag, "C · green", a, suffix="a")
            add(tag, "NO · yellow", b, suffix="b")
            add("A1", b, tag + " NO", suffix="b")
            data[tag].append(("NC · white", "Unused", "Isolate separately", sheet, "—", "HOLD"))
            continue
        if path in ("SB1L", "SB2L"):
            for lead in (a, b):
                add(group(lead), lead, "Unassigned", "Ring lead · isolated")
            continue
        if path in power.FUSES:
            tag = power.FUSES[path]
            add(group(a), a, tag + " input", suffix="a")
            add(tag, "Input", a, suffix="a")
            add(tag, "Output", b, suffix="b")
            add(group(b), b, tag + " output", suffix="b")
            continue
        if path in power.BREAKERS:
            tag = power.BREAKERS[path]
            add(tag, "Line side TBD", a)
            add(tag, "Load side TBD", b)
        if sheet in ("E01", "E01B"):
            add("POWER", a, b)
        if sheet == "E03" and path.startswith("ST"):
            add("STOP", a, b)
        if path in ("AC6", "AC7"):
            add("PUMPS", b, a)
        if re.fullmatch(r"I\d\d", path) and path != "I15":
            add("FIELD", via, a + " / " + b, "Trace both sides")
        contact = via.endswith((" NO", " NC")) and state == "Proposed"
        for local, other, side in ((a, b, "a"), (b, a, "b")):
            tag = group(local)
            if tag:
                add(tag, local, other, suffix=side if contact else "")
        if not any(r[4] in (path, path+"a", path+"b") for items in data.values() for r in items):
            raise ValueError("Unindexed path " + path)

    for tag, pin in power.check(rows):
        data[tag].append((tag + " " + pin, "No wire", "Unallocated landing", "—", "—", "Spare"))
    for h, pins in headers.items():
        assert len(pins) == (40 if h == 1 else 34)
        for n, signal in enumerate(pins, 1):
            term = f"XT{h}.{n}"
            if term not in used:
                data[f"XT{h}"].append((term, f"C{h+1} → A3 P{h}.{n} {signal}",
                                      "Leave field side open", "—", "—", "Unused"))
    rev = ET.parse(ROOT / "qet/3040.qet").find("diagram").get("indexrev")
    lines = [f"# 3040 wiring legend · Review {rev}", "",
             f"{len(rows)} scheduled paths · [QElectroTech](qet/3040.qet) · [E07 schedule](connections.md) · [Conductor worksheet](conductors.csv) · [BOM](../panel-selections.md)", "",
             "Search a terminal such as **TB6.16** or follow a device link. Match the sheet and path at both ends. A contact or inline fuse splits a path into **a** before and **b** after the contact. The opposite endpoint can be beyond a switch, fuse or interface. A row does not imply a direct jumper.", "",
             "**HOLD** means unresolved or intentionally unused. Proposed routes are unverified. Trace only with hazardous energy isolated. Unlisted pins have no documented assignment here. See the [power map](power.md). Bus numbers are placeholders. 00 is the feed. P and R are positive and return.", "",
             " · ".join(f"[{tag} {name}](#{tag.lower()})" for tag,name in NAMES.items()), ""]
    lines += ["[Axis switch evidence](../io-register.md#axis-switch-evidence) · F06 is open. Two limits per axis are documented. The shared input model is for SIM. I06–I08 reserve space only. No dedicated home contacts are documented.", ""]
    notes = {
        "X5": "F3 auxiliary branch. P01/R01 serve A2, 02–04 serve the wheels and R05 returns the enable switch. A1 has its own supply pair.",
        "A1": "L07 summarizes C1.7 and C1.8. Repeated references to TB4.13 and TB4.18 require a reviewed breakout. O04, O05 and I15 are spare.",
        "X24A": "Same PS2 source as X24B. P and R are separate rails.",
        "X24B": "Shares PS2 with X24A. The status and button returns are shared per Mesa input pair.",
        "XAC": "Filter load side. Separate line and neutral rails. Confirm VFD input rating before release.",
        "PS3": "NDR-480-24 footprint only. TB2.2 and TB2.4 are spare, potentially energized terminals.",
        "PUMPS": "Both pumps are manual. AC6 and AC7 identify survey paths only. Neither has a Mesa connection.",
        "A3": "P2.7–10 need external bias before using reserved throws. AVDD is the analog reference.",
    }
    for tag,name in NAMES.items():
        lines += [f"## {tag}", "", f"**{name}**", ""]
        if tag in ("XT1", "XT2"):
            lines += ["Proposed 1:1 numbering. Read the printed odd/even terminal IDs. Verify the disconnected assembly before use. Unused pins may carry power. [Cable checks](../panel-bom.md#ribbon-breakouts) · [Mesa pin tables](https://www.mesanet.com/pdf/parallel/7i73man.pdf)", ""]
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
