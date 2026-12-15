"""Check the review project against E07. Run with Python 3, no packages required."""
from pathlib import Path
from collections import Counter
import csv
import xml.etree.ElementTree as ET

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
assert len(pages) == len({r["Sheet"] for r in schedule})
for page in pages:
    code = page.get("title").split()[0]
    labels = " ".join(i.get("text") for i in page.findall("inputs/input"))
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
        split = row["Function or contact"].endswith((" NO", " NC"))
        for suffix in ("a", "b") if split else ("",):
            expected[code, path + suffix] += 1
assert actual == expected, (actual - expected, expected - actual)
print(len(pages), "folios,", len(definitions), "symbols,", sum(actual.values()), "conductors,", sum(r["State"]=="HOLD" for r in schedule), "holds")
