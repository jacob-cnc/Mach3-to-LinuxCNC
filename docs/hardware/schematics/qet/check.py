"""Check the review project against E07. Run with Python 3, no packages required."""
from pathlib import Path
from collections import Counter
import csv
import subprocess
import sys
import xml.etree.ElementTree as ET

if not __debug__:
    raise SystemExit("Run without -O so electrical drawing assertions are enabled")

root = Path(__file__).resolve().parent
project = ET.parse(root / "3040.qet")
definitions = {}
for entry in project.findall("collection/category/element"):
    name = entry.get("name")
    definition = entry.find("definition")
    standalone = ET.parse(root / "symbols" / name).getroot()
    assert ET.canonicalize(ET.tostring(definition), strip_text=True) == ET.canonicalize(ET.tostring(standalone), strip_text=True), name
    definitions["embed://import/" + name] = definition

with (root.parent / "paths.csv").open(encoding="utf-8-sig") as stream:
    schedule = list(csv.DictReader(stream))
expected = Counter()
actual = Counter()
pages = project.findall("diagram")
codes = [p.get("title").split()[0] for p in pages]
assert len(set(codes)) == len(codes)
assert set(codes) == {"E00"} | {r["Sheet"] for r in schedule}
assert codes[0] == "E00" and not pages[0].findall("conductors/conductor")
for page in pages:
    code = page.get("title").split()[0]
    labels = " ".join(i.get("text") for i in page.findall("inputs/input"))
    if code == "E06A":
        assert "No negative switches" in labels and "NC assumed" in labels
    if code == "E06B":
        assert "I08 unused" in labels
    pins = {}
    for item in page.findall("elements/element"):
        symbol = definitions[item.get("type")]
        for pin in symbol.findall("description/terminal"):
            key = item.get("uuid"), pin.get("uuid")
            assert key not in pins
            pins[key] = (int(item.get("x")) + int(pin.get("x")), int(item.get("y")) + int(pin.get("y")), pin.get("orientation"))
    used = set()
    for wire in page.findall("conductors/conductor"):
        ends = [(wire.get("element"+i), wire.get("terminal"+i)) for i in "12"]
        assert not used.intersection(ends)
        used.update(ends)
        (x, y, a), (u, v, b) = [pins[key] for key in ends]
        assert x < u and y == v and (a, b) == ("e", "w")
        actual[code, wire.get("num")] += 1
    for row in schedule:
        if row["Sheet"] != code:
            continue
        path = row["Path"]
        if row["State"] == "HOLD":
            assert path + "    HOLD" in labels, path
            continue
        split = row["Function or contact"].endswith((" NO", " NC")) or "inline fuse" in row["Function or contact"]
        for suffix in ("a", "b") if split else ("",):
            expected[code, path + suffix] += 1
assert actual == expected, (actual - expected, expected - actual)

# Match both E07 formats and keep open interfaces from acquiring conductors.
markdown = (root.parent / "connections.md").read_text(encoding="utf8")
table = []
for line in markdown.splitlines():
    if line.startswith("## E"):
        sheet = line.split()[1]
    elif line.startswith("| ") and not line.startswith("| Path "):
        table.append([sheet] + [v.strip() for v in line.strip("|").split("|")])
assert table == [list(row.values()) for row in schedule], "E07 Markdown and CSV differ"
by_id = {r["Path"]: r for r in schedule}
assert len(by_id) == len(schedule)
for key in ("I00", "I02", "I04", "I06", "I07", "I08", "C07", "I15", "O04", "O05", "AC6", "AC7", "SB1L", "SB2L",
            "P05.5", "P05.6", "P06.5", "P06.6"):
    assert by_id[key]["State"] == "HOLD", key
for key in ("I15", "O04", "O05"):
    assert "Spare" in by_id[key]["Function or contact"]
assert "manual" in by_id["AC6"]["Function or contact"]
assert "manual" in by_id["AC7"]["Function or contact"].lower()
assert by_id["O05"]["Endpoint B"] == "Unassigned"
assert "K3" not in ET.tostring(project.getroot(), encoding="unicode")
assert len(project.findall(".//elements/element[@type='embed://import/selector_1P6T.elmt']")) == 2
# A valid conductor number on the wrong row must also fail. Match the
# printed single-port blocks and both sides of every series contact.
def normalized(value):
    return " ".join(value.split())

for page in pages:
    code = page.get("title").split()[0]
    devices = {e.get("uuid"): e for e in page.findall("elements/element")}
    wires = {w.get("num"): w for w in page.findall("conductors/conductor")}
    for row in schedule:
        if row["Sheet"] != code or row["State"] == "HOLD":
            continue
        key = row["Path"]
        kind = row["Function or contact"].split()[-1]
        fuse = "inline fuse" in row["Function or contact"]
        if fuse or kind in ("NO", "NC"):
            first, last = wires[key+"a"], wires[key+"b"]
            middle = first.get("element2")
            assert middle == last.get("element1"), key
            symbol = "inline_fuse" if fuse else "contact_" + kind
            assert devices[middle].get("type") == f"embed://import/{symbol}.elmt", key
            if fuse:
                assert any(row["Function or contact"] in n.get("text") and
                           int(n.get("y")) + 36 == int(devices[middle].get("y"))
                           for n in page.findall("inputs/input")), key
        else:
            first = last = wires[key]
        for side, wire, field in [("1", first, "Endpoint A"), ("2", last, "Endpoint B")]:
            item = devices[wire.get("element"+side)]
            definition = definitions[item.get("type")]
            texts = definition.findall("description/text")
            terminals = definition.findall("description/terminal")
            expected_label = normalized(row[field])
            if len(terminals) == 1:
                assert [normalized(t.get("text")) for t in texts] == [expected_label], (key, field, expected_label, [t.get("text") for t in texts])
            else:
                assert side == "1" and code in ("E06D", "E06E", "E06F"), key
                pin = next(t for t in terminals if t.get("uuid") == wire.get("terminal1"))
                labels = [t.get("text") for t in texts if int(t.get("x")) == 135 and int(t.get("y")) == int(pin.get("y")) + 4]
                assert labels == [expected_label.split(" ", 1)[1]], (key, labels)


# Held paths have no wire numbers to compare. Check the physical row against
# the schedule so a swapped spare or a stale pump annotation cannot pass.
for key in [k for k, r in by_id.items() if r["State"] == "HOLD"]:
    row = by_id[key]
    page, = [pg for pg in pages if pg.get("title").split()[0] == row["Sheet"]]
    note, = [n for n in page.findall("inputs/input") if key + "    HOLD" in n.get("text")]
    assert normalized(row["Function or contact"]) in normalized(note.get("text")), key
    # The HOLD label is 15 drawing units above its terminal row.
    y = float(note.get("y")) + 15
    blocks = sorted((e for e in page.findall("elements/element")
                     if abs(float(e.get("y")) - y) < 5), key=lambda e: float(e.get("x")))
    if row["Sheet"] in ("E06D", "E06E"):
        # These multi-port devices have wired and reserved pins on the same
        # symbol. Identify the body by the wired first channel on this device.
        first_id = key.split(".")[0] + ".1"
        first, = [w for w in page.findall("conductors/conductor") if w.get("num") == first_id]
        body, = [e for e in page.findall("elements/element")
                 if e.get("uuid") == first.get("element1")]
        symbol = definitions[body.get("type")]
        tag, label = normalized(row["Endpoint A"]).split(" ", 1)
        assert normalized(by_id[first_id]["Endpoint A"]).split()[0] == tag, key
        pin, = [t for t in symbol.findall("description/terminal")
                if float(body.get("y")) + float(t.get("y")) == y]
        labels = [t.get("text") for t in symbol.findall("description/text")
                  if int(t.get("x")) == 135 and int(t.get("y")) == int(pin.get("y")) + 4]
        assert labels == [label], (key, labels)
        assert not any(w.get("element"+i) == body.get("uuid") and
                       w.get("terminal"+i) == pin.get("uuid")
                       for w in page.findall("conductors/conductor") for i in "12"), key
        fields = ("Endpoint B",)
    else:
        fields = ("Endpoint A", "Endpoint B")
    if row["Function or contact"].startswith("QF"):
        assert len(blocks) == 3 and blocks[1].get("type") == "embed://import/din_breaker.elmt", key
        blocks.pop(1)
    assert len(blocks) == len(fields), (key, "unexpected open endpoint count")
    for item, field in zip(blocks, fields):
        definition = definitions[item.get("type")]
        label, = definition.findall("description/text")
        assert normalized(label.get("text")) == normalized(row[field]), (key, field)
        assert not any(item.get("uuid") in (w.get("element1"), w.get("element2"))
                       for w in page.findall("conductors/conductor")), (key, "must remain open")

# Confirm breakout annotations sit on the matching A3 terminal row.
for row in schedule:
    endpoint = normalized(row["Endpoint B"])
    if not endpoint.startswith("A3 P"):
        continue
    page, = [pg for pg in pages if pg.get("title").split()[0] == row["Sheet"]]
    device, = [e for e in page.findall("elements/element")
               if any(normalized(t.get("text")) == endpoint for t in
                      definitions[e.get("type")].findall("description/text"))]
    y = int(device.get("y")) - (15 if row["State"] == "HOLD" else 29)
    assert any(int(note.get("y")) == y and normalized(row["Function or contact"]) in
               normalized(note.get("text")) for note in page.findall("inputs/input")), endpoint

subprocess.run([sys.executable, "-B", str(root.parent / "legend.py")], check=True)
subprocess.run([sys.executable, "-B", str(root.parents[3] / "tools/wire_finder.py")], check=True)
print(len(pages), "folios,", len(definitions), "symbols,", sum(actual.values()), "conductors,",
      sum(r["State"] == "HOLD" for r in schedule), "open paths checked at both ends")
