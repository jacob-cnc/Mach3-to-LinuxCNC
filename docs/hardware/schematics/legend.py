"""Build the device index from E07. Run without flags to verify the checked-in copy."""
from collections import defaultdict
from pathlib import Path
import csv
import io
import power
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
NAMES = {
    **{"LS" + axis: axis + " linear scale" for axis in "XYZ"},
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


def panel_index(candidate):
    buttons = {"cycle-start": "10", "cycle-pause": "11"}
    defaults = {"feed-override": "1.0", "spindle-override": "1.0",
                "rapid-select": "2", "jog-select": "0", "wheel-data-valid": "0"}
    if candidate:
        def commands(path):
            for line in path.read_text(encoding="utf8").splitlines():
                words = line.partition("#")[0].split()
                if words:
                    yield words

        folder = candidate.parent
        files = [line.partition("#")[0].partition("=")[2].strip()
                 for line in (folder / "industry-mill-live.ini").read_text(encoding="utf8").splitlines()
                 if line.partition("=")[0].strip() == "HALFILE"]
        if candidate.name not in files or "no-panel.hal" not in files:
            raise ValueError("Review live INI panel selection")
        board = list(commands(candidate))
        panel = list(commands(folder / "no-panel.hal"))
        if sorted(panel) != sorted(["sets", k, v] for k, v in defaults.items()):
            raise ValueError("Review no-panel defaults")
        for name, pin in buttons.items():
            if ["net", name, "hm2_7i95.0.inm.00.input-" + pin] not in board:
                raise ValueError("Review cabinet input " + name)
        for cmd in board:
            if cmd[0] in ("net", "sets") and cmd[1] in (*defaults, "mpg-x", "mpg-y", "mpg-z"):
                raise ValueError("Review panel source " + cmd[1])

    return [
        "### Cabinet buttons and panel defaults", "",
        "The [live draft](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/aaa1030/config/live) "
        "loads no-panel.hal. E06B cabinet contacts remain on the 7I95T. "
        "E06D-F show the proposed 7I73 installation. SIM inputs can differ.", "",
        "| Path | Signal | Live draft source or behavior |",
        "|---|---|---|",
        *[f"| I{pin} | {name} | 7I95T inm.00.input-{pin} |" for name, pin in buttons.items()],
        "| P00-P02 | mpg-x / mpg-y / mpg-z | Wheel jogging disabled (wheel-data-valid = 0) |",
        *[f"| P0{i} | {name} | Fixed at {value} ({meaning}) |"
          for i, ((name, value), meaning) in enumerate(zip(defaults.items(),
              ["100%", "100%", "25% rapid, equivalent to SW1 position 2", "invalid, no jog increment"]), 3)],
        "", "When adding the panel, remove each fixed assignment as its hardware writer takes over. "
        "Keep selector positions 5 and 6 on HOLD.", ""]


def feedback_index(rows, candidate=None):
    """Cross-reference E04/E04B against literal nets in one HAL file."""
    source = candidate or ROOT.parents[2] / "config/review/xyz-scales.hal.in"
    board = "hm2_7i95.0" if candidate else "[MESA](BOARD)"
    nets = defaultdict(list)
    settings = defaultdict(list)
    for line in source.read_text(encoding="utf8").splitlines():
        words = line.partition("#")[0].split()
        if words[:2] == ["sets", "xyz-feedback-permit"]:
            raise ValueError(f"Review forced feedback permit in {source.name}")
        if words[:1] == ["setp"] and len(words) >= 2:
            settings[words[1]].append(words[2:])
        if words[:1] == ["net"]:
            nets[words[1]].extend(w for w in words[2:] if w not in ("=>", "<=", "<=>"))
    expected = [f"permit-{a}.in-01" for a in "xyz"]
    if candidate:
        expected.append("estop-chain.in-02")
    if sorted(nets["xyz-feedback-permit"]) != sorted(expected):
        raise ValueError(f"Review xyz-feedback-permit endpoints in {source.name}")
    paths = {row[1]: row for row in rows if row[0] == "E04"}
    result = [
        "### Closed-loop axis trace", "",
        "Start with the [DE9 and TB1 pins](#raw-scale-counts) above. "
        "The proposed loop uses measured position for both joint and PID feedback. "
        "The step generator reports a pulse estimate, which cannot confirm table movement.", "",
        "| Axis | Command | Measured feedback | PID output to velocity input | Pulse estimate | E04 step / direction / common |",
        "|---|---|---|---|---|---|",
    ]
    enables = ["", "### Drive enable trace", "",
               "The review fragment ends at PID and stepgen enable. The LIVE template adds "
               "an estop-enable input to each gate and assigns these SSR outputs. "
               "Those assignments do not qualify physical drive wiring.", "",
               "| Joint request | Gate | Signal | LIVE SSR | E04 connection | Status |",
               "|---|---|---|---|---|---|"]
    for i, axis in enumerate("xyz"):
        joint, pid = f"joint.{i}", f"pid.{axis}"
        enc, step = f"{board}.encoder.{i:02}", f"{board}.stepgen.{i:02}"
        gate = "permit-" + axis
        for pin, value in {
            enc + ".counter-mode": "0",
            enc + ".scale": f"[JOINT_{i}]ENCODER_SCALE",
            step + ".control-type": "1",
            step + ".position-scale": f"[JOINT_{i}]STEP_SCALE",
        }.items():
            if settings[pin] != [[value]]:
                raise ValueError(f"Review {pin} in {source.name}, expected one {value}")
        for index, signal in enumerate([axis + "-amp-request", "xyz-feedback-permit"]
                                       + (["estop-enable"] if candidate else [])):
            pin = f"{gate}.in-{index:02}"
            if [name for name, pins in nets.items() for p in pins if p == pin] != [signal]:
                raise ValueError(f"Review {pin} in {source.name}, expected {signal}")
        ssr = f"ssr.00.out-{i+1:02}"
        tag = f"O{i+1:02}"
        row = paths[tag]
        if row[5] != "HOLD" or not row[4].startswith(f"D{i+1} "):
            raise ValueError(f"Review E04 {tag} drive or status")
        enables.append(f"| `{axis}-amp-request` | `{gate}.and` | `{axis}-enable` | "
                       f"`{ssr}` | {tag} {' '.join(row[2].split())} → {' '.join(row[4].split())} | HOLD |")
        required = {
            "amp-request": [joint + ".amp-enable-out", gate + ".in-00"]
                           + ([f"amp-any.in-{i:02}"] if candidate else []),
            "enable": [gate + ".and", pid + ".enable", step + ".enable"]
                      + ([board + "." + ssr] if candidate else []),
            "scale-counts": [enc + ".rawcounts"],
            "pos-cmd": [joint + ".motor-pos-cmd", pid + ".command"],
            "pos-fb": [enc + ".position", pid + ".feedback", joint + ".motor-pos-fb"],
            "pid-out": [pid + ".output", step + ".velocity-cmd"],
            "pulse-estimate": [step + ".position-fb"],
        }
        for suffix, pins in required.items():
            name = f"{axis}-{suffix}"
            if sorted(nets[name]) != sorted(pins):
                raise ValueError(f"Review {name} in {source.name}: {nets[name]}")
        letter = axis.upper()
        ids = [f"M{2*i+1:02}", f"M{2*i+2:02}", "V" + letter]
        links = []
        for tag in ids:
            row = paths[tag]
            origin, dest = (" ".join(row[n].split()) for n in (2, 4))
            if row[5] != "Proposed" or not dest.startswith(f"D{i+1} "):
                raise ValueError(f"Review E04 {tag} drive or status")
            links.append(f"{tag} {origin} → {dest}")
        result.append(f"| [LS{letter}](#ls{axis}) | `{axis}-pos-cmd` from {joint} | "
                      f"`{axis}-pos-fb` from encoder.{i:02} | `{axis}-pid-out` → stepgen.{i:02} | "
                      f"`{axis}-pulse-estimate` | " + "<br>".join(links) + " |")
    return result + enables + ["", "Each gate takes the joint request and `xyz-feedback-permit`. "
                     "Neither axis file supplies the permit. The optional guard fragment is outside startup. "
                     "The [review HAL fragment](../../../config/review/xyz-scales.hal.in) "
                     "defines the shared signals. "
                     "See [scale evidence](../linear-scales.md) for the separate following-error display.", ""]


def scale_index(rows, lookup=None):
    paths = {r[1]: r for r in rows if r[0] == "E04B"}
    result = [
        "### Raw scale counts", "",
        "The LIVE draft shows these signed counts above the HAL table in Diagnostics. "
        "The 7I73 handwheels P00–P02 request jogs. They do not measure table position. "
        "Offline and SIM cannot confirm physical feedback.", "",
        "| E04B scale | A1 TB1 pins in DE9 order (+5 V, 0 V, A, B) | Raw HAL signal | F09 start / end | Position feedback |",
        "|---|---|---|---|---|",
    ]
    for i, axis in enumerate("xyz"):
        tag = "LS" + axis.upper()
        pins = []
        for n, (leg, offset, terminal) in enumerate((
                ("+5V", 6, "+5V"), ("0V", 3, "GND"),
                ("A", 1, f"QA{i}"), ("B", 4, f"QB{i}")), 1):
            path = f"{tag}.{n}"
            pin = 8 * i + offset
            row = paths.get(path)
            if not row or tuple(row[2:5]) != (
                    f"{tag} DE9.{n} {leg}", f"{axis.upper()} scale / ENC{i} / {leg}",
                    f"A1 TB1.{pin} {terminal}"):
                raise ValueError(f"Review E04B mapping for {path}")
            pins.append(str(pin))
            if lookup is not None:
                lookup.setdefault(path, []).append(
                    f"Feedback · {axis}-scale-counts · {axis}-pos-fb · joint {i}")
        result.append(f"| [{tag}](#{tag.lower()}) / ENC{i} | {', '.join(pins)} | "
                      f"`{axis}-scale-counts` | `enc{i}_start` / `enc{i}_end` | "
                      f"`{axis}-pos-fb` → PID {axis.upper()} and joint {i} |")
    return result + ["", "Use the [F09 worksheet](../scale-readings.csv) with "
                     "[independent travel evidence](../linear-scales.md). "
                     "Discard interrupted readings. Leave DE9 pins 5–9 open.", ""]


def diagnostic_index(rows, register, lookup=None, traces=None):
    paths = {r[1]: r for r in rows}
    signals = {}
    for line in register.splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) == 7 and cells[3] in ("IN", "OUT"):
            sid = cells[0]
            if sid in signals:
                raise ValueError(f"Repeated register ID {sid}")
            signals[sid] = cells
    expected = {f"{prefix}{n:02}" for prefix, first, end in
                (("I", 0, 18), ("O", 0, 6), ("M", 1, 7), ("S", 1, 3), ("P", 0, 7))
                for n in range(first, end)}
    if set(signals) != expected:
        raise ValueError("Review changed diagnostic IDs")

    def reference(path):
        sheet, _, _, via, _, state = paths[path]
        if state == "HOLD":
            return f"{sheet} {path} HOLD"
        if "inline fuse" in via or via.endswith((" NO", " NC")):
            return f"{sheet} {path}a / {path}b"
        return f"{sheet} {path}"

    result = ["## Diagnostic index", "",
              "Look up the GUI ID in the [register](../io-register.md). The sheet here is the actual drawing location. "
              "HOLD paths have no conductor. Shared returns are listed separately. Panel groups include their supply and return paths. "
              "Candidate resources are unverified and do not establish HAL bindings.", "",
              "| ID | Function | Role | Candidate resource | Sheet and conductor or open path | Shared return |",
              "|---|---|---|---|---|---|"]
    for sid, (_, _, label, _, resource, role, _) in signals.items():
        ids, common = [sid], "—"
        shared = None
        if sid.startswith(("M", "S", "O")):
            pair = re.fullmatch(r"(TB[0-9]+)[.]([0-9]+)/([0-9]+)", resource.split()[-1])
            if not pair:
                raise ValueError(f"Missing terminal pair for {sid}")
            block, low, high = pair.groups()
            if sid == "O00":
                ids = ["O00a", "O00b"]
                ends = (paths["O00a"][4], paths["O00b"][2])
                wanted = (f"A1 {block}.{high} OUT0+", f"A1 {block}.{low} OUT0-")
            elif sid.startswith("O"):
                ends = (paths[sid][2],)
                wanted = (f"A1 {block}.{low}(-) / {high}(+)",)
            else:
                ends = (paths[sid][2],)
                if sid.startswith("S"):
                    signal = "PWM0+" if sid == "S01" else "DIR+"
                    wanted = (f"A1 {block}.{high} {signal}",)
                    shared = "S03"
                    common = reference(shared)
                else:
                    generator, kind, _ = resource.split()
                    wanted = (f"A1 {block}.{low} {kind.upper()}{generator[2:]}-",)
            if tuple(" ".join(e.split()) for e in ends) != wanted:
                raise ValueError(f"Register output mismatch for {sid}")
        elif sid.startswith("P"):
            pins = range(7) if sid in ("P05", "P06") else range(1, 4 if sid in ("P03", "P04") else 5)
            ids = [f"{sid}.{pin}" for pin in pins]
        elif sid.startswith("I"):
            n = int(sid[1:])
            first = n - n % 2
            ret = f"C{first + 1:02}"
            pin, terminal, _, com = resource.split()
            block = terminal.split(".")[0]
            if (" ".join(paths[sid][4].split()) != f"A1 {terminal} {pin}"
                    or " ".join(paths[ret][4].split()) != f"A1 {block}.{com} COM{first}/{first + 1}"):
                raise ValueError(f"Register terminal or shared return mismatch for {sid}")
            shared = ret
            common = reference(shared) + f" ({block}.{com})"
            if sid in ("I00", "I02", "I04", "I06", "I07", "I08"):
                label += " · reserved only, absent"
            elif sid in ("I01", "I03", "I05"):
                label += " · also home"
        if traces is not None:
            traces[sid] = (role, ids + ([shared] if shared else []))
        if lookup is not None:
            for path in ids:
                lookup.setdefault(path, []).append(f"{sid} · {role} · {label}")
            if shared:
                lookup.setdefault(shared, []).append(f"Shared return for {sid} · {role}")
        result.append("| " + " | ".join((sid, label, role, resource,
                      "<br>".join(map(reference, ids)), common)) + " |")
    return result + [""]


def diagnostic_paths(traces):
    """Index signal, common and feedback paths for both lookup formats."""
    related = defaultdict(list)
    for sid, (role, paths) in traces.items():
        for path in paths:
            related[path].append(sid)
        if sid.startswith("M"):
            # The GUI also shows the four scale leads on both motion rows.
            for pin in range(1, 5):
                related[f"LS{role[0].upper()}.{pin}"].append(sid)
    return related


def build(candidate=None, export=None):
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
            if path in ("I00", "I02", "I04", "I06", "I07", "I08"):
                status = "Absent · leave open"
            elif path in ("I01", "I03", "I05"):
                status = "Positive limit and home · NC unverified"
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
    rev = ET.parse(ROOT / "qet/3040.qet").getroot().get("title").split()[-4]
    lines = [f"# 3040 wiring legend · Review {rev}", "",
             f"{len(rows)} scheduled paths · [Filterable device legend](legend.csv) · [QElectroTech](qet/3040.qet) · [E07 schedule](connections.md) · [Conductor worksheet](conductors.csv) · [BOM](../panel-selections.md)", "",
             "Search a terminal such as **TB6.16** or follow a device link. Match the sheet and path at both ends. A contact or inline fuse splits a path into **a** before and **b** after the contact. The opposite endpoint can be beyond a switch, fuse or interface. A row does not imply a direct jumper.", "",
             "**HOLD** means unresolved or intentionally unused. Proposed routes are unverified. Trace only with hazardous energy isolated. Unlisted pins have no documented assignment here. See the [power map](power.md). Bus numbers are placeholders. 00 is the feed. P and R are positive and return.", "",
             " · ".join(f"[{tag} {name}](#{tag.lower()})" for tag,name in NAMES.items()), ""]
    lines += ["[F06 survey](../io-register.md#axis-switch-evidence) matches E06A. Only I01, I03 and I05 are fitted as positive limits and homes. Leave I00, I02, I04 and I06–I08 open.", ""]
    traces = {}
    lines += diagnostic_index(rows, (ROOT.parent / "io-register.md").read_text(encoding="utf8"),
                              traces=traces)
    related = diagnostic_paths(traces)
    lines += panel_index(candidate)
    lines += scale_index(rows)
    lines += feedback_index(rows)
    if candidate is not None:
        feedback_index(rows, candidate)
    notes = {
        **{"LS" + axis: "DE9 pins 5–9 open. Verify each scale independently. See [feedback design](../linear-scales.md)." for axis in "XYZ"},
        "X5": "F3 auxiliary branch. P01/R01 serve A2, 02–04 serve the wheels and R05 returns the enable switch. A1 has its own supply pair.",
        "A1": "L07 summarizes C1.7 and C1.8. Repeated references to TB4.13 and TB4.18 require a reviewed breakout. O04, O05 and I15 are spare.",
        "X24A": "Same PS2 source as X24B. P and R are separate rails.",
        "X24B": "Shares PS2 with X24A. The status and button returns are shared per Mesa input pair.",
        "XAC": "Filter load side. Separate line and neutral rails. Confirm VFD input rating before release.",
        "PS3": "NDR-480-24 footprint only. TB2.2 and TB2.4 are spare, potentially energized terminals.",
        "FIELD": "E06B HOLD. WP500 3 V cell. XPR 1 red COM and 2 black signal to IF12 only. Setter XPR 3 yellow and 4 green to IF13. Park 5 red and 6 black separately for overtravel. TB6.21 is field return only.",
        "PUMPS": "Both pumps are manual. AC6 and AC7 identify survey paths only. Neither has a Mesa connection.",
        "A3": "P2.7–10 need external bias before using reserved throws. AVDD is the analog reference.",
    }
    if export is not None:
        export.writerow(["Review", "Device", "Component", "Local pin or point",
                         "Other endpoint", "Via or function", "Sheet", "Path", "State", "Device notes",
                         "Diagnostics IDs", "Register roles"])
    # Held field leads are detail rows, not released conductor IDs.
    for terminal, lead, landing, path in (
        (1, "WP500 red COM", "IF12 isolated COM", "I12"),
        (2, "WP500 black signal", "IF12 sense", "I12"),
        (3, "Setter yellow", "IF13 measurement A", "I13"),
        (4, "Setter green", "IF13 measurement B", "I13"),
        (5, "Setter red", "Park separately / overtravel", "Unassigned"),
        (6, "Setter black", "Park separately / overtravel", "Unassigned"),
    ):
        data["FIELD"].append((f"XPR {terminal}", lead, landing, "E06B", path, "HOLD"))
    for tag,name in NAMES.items():
        lines += [f"## {tag}", "", f"**{name}**", ""]
        note_start = len(lines)
        if tag in ("XT1", "XT2"):
            lines += ["Proposed 1:1 numbering. Read the printed odd/even terminal IDs. Verify the disconnected assembly before use. Unused pins may carry power. [Cable checks](../panel-bom.md#ribbon-breakouts) · [Mesa pin tables](https://www.mesanet.com/pdf/parallel/7i73man.pdf)", ""]
        if tag in notes:
            lines += [notes[tag], ""]
        if tag in ("SB1", "SB2"):
            lines += ["Harness colors from listing only. Verify actual contact continuity and LED polarity. Red and black are separate leads.", ""]
        note = " ".join(lines[note_start:]).strip()
        note = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", note)
        lines += ["| Local pin or point | Other endpoint | Via or function | Sheet | Path | State |",
                  "|---|---|---|---|---|---|"]
        if not data[tag]:
            raise ValueError(tag)
        for row in sorted(data[tag], key=key):
            if export is not None:
                path = row[4]
                # Resolve contact legs only after checking exact E07 keys
                # so separate O00a and O00b entries retain their identity.
                if path not in related and path.endswith(("a", "b")):
                    path = path[:-1]
                ids = related.get(path, ())
                fields = [rev, tag, name, *row, note, " ".join(ids),
                          " ".join(traces[sid][0] for sid in ids)]
                export.writerow(["'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v
                                 for v in fields])
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")
    lines += ["Generated from E07. Run `python docs/hardware/schematics/legend.py --write` after changes, then run `python docs/hardware/schematics/qet/check.py`.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    file = ROOT / "legend.md"
    candidate = None
    if len(sys.argv) == 3 and sys.argv[1] == "--hal":
        candidate = Path(sys.argv[2])
    elif sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("Usage: legend.py [--write | --hal PATH]")
    buffer = io.StringIO()
    result = build(candidate, csv.writer(buffer, lineterminator="\n"))
    spreadsheet = file.with_suffix(".csv")
    if sys.argv[1:] == ["--write"]:
        file.write_bytes(result.encode("utf8"))
        spreadsheet.write_bytes(buffer.getvalue().encode("utf-8-sig"))
    elif (file.read_text(encoding="utf8") != result or
          not spreadsheet.exists() or spreadsheet.read_text(encoding="utf-8-sig") != buffer.getvalue()):
        raise SystemExit("Stale wiring legend. Run legend.py --write")
    print("Wiring legend matches E07")
    if candidate is not None:
        print(f"Panel defaults, cabinet inputs and 21 XYZ net endpoint sets, gate inputs and axis scale bindings match {candidate}")
