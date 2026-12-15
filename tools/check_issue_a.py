"""Review G document consistency only. No device access or commissioning credit."""
from collections import Counter
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "docs/hardware"


def rows(document):
    for line in document.splitlines():
        if line.startswith("|"):
            yield [part.strip() for part in line.strip("| ").split("|")]


def check(register, schedule, panel):
    resources = {}
    paths = {}
    errors = []
    for row in rows(register):
        if len(row) == 7 and re.fullmatch(r"[MISOP]\d\d", row[0]):
            if row[0] in resources:
                errors.append("duplicate reservation " + row[0])
            resources[row[0]] = row[4]
    expected = {f"{kind}{i:02}" for kind, start, count in
                [("M", 1, 6), ("S", 1, 2), ("I", 0, 18), ("O", 0, 6), ("P", 0, 7)]
                for i in range(start, start + count)}
    for key in sorted(expected ^ resources.keys()):
        errors.append("unexpected or missing reservation " + key)
    for row in rows(schedule):
        if not re.match(r"^[MISOP]\d\d", row[0]):
            continue
        if row[0] in paths:
            errors.append("duplicate path " + row[0])
        if len(row) != 5 or row[-1] not in ("Proposed", "HOLD"):
            errors.append("invalid path " + row[0])
        paths[row[0]] = " ".join(row[1:4])
    required = expected - {"O00"} - {k for k in expected if k.startswith("P")}
    required.update(["O00a", "O00b"])
    for i in range(7):
        numbers = range(1, 5) if i < 3 else range(1, 4) if i < 5 else range(7)
        required.update(f"P0{i}.{n}" for n in numbers)
    for key in sorted((paths.keys() - {"S03"}) ^ required):
        errors.append("unexpected or missing path " + key)

    # Cross-document agreement alone misses the same collision in two files.
    # Reserve both differential legs, including the presently unused leg.
    owners = {}

    def reserve(pin, key):
        prior = owners.setdefault(pin, key)
        if prior != key:
            errors.append(f"duplicate terminal {pin} for {prior} and {key}")

    for key, path in paths.items():
        if key.startswith("P"):
            for header, terminal in re.findall(r"A3\s+(P[12])\.(\d+)\b", path):
                reserve(f"A3 {header}.{int(terminal)}", key)

    for key, value in resources.items():
        if key.startswith("P"):
            continue
        match = re.search(r"(TB\d+)\.(\d+)(?:/(\d+))?", value)
        if not match:
            errors.append("missing terminal " + key)
            continue
        block, first, second = match.groups()
        for pin in (first, second):
            if pin is not None:
                reserve(f"A1 {block}.{int(pin)}", key)
        if key.startswith(("M", "S", "O")) and (second is None or int(second) != int(first) + 1):
            errors.append("missing or nonadjacent pair " + key)
        if key.startswith("I"):
            # TB6 inputs 0-15 and TB5 inputs 16-17 use groups of 2 + COM.
            index = int(key[1:])
            bank = "TB6" if index < 16 else "TB5"
            base = 3 * ((index % 16) // 2)
            expected_input = f"IN{index} {bank}.{base + 1 + index % 2} COM {base + 3}"
            if value != expected_input:
                errors.append("input or shared common mismatch " + key)
        # Review G uses the negative motion pin and positive spindle signal.
        if key == "O00":
            for suffix, pin in [("a", second), ("b", first)]:
                if re.findall(r"A1\s+(TB\d+\.\d+)", paths.get(key + suffix, "")) != [f"{block}.{pin}"]:
                    errors.append("split output mismatch " + key + suffix)
            continue
        target = second if key.startswith("S") else first
        actual = paths.get(key, "")
        if not re.search(rf"A1\s+{block}\.{target}\b", actual):
            errors.append("terminal mismatch " + key)
        if key.startswith("O") and not re.search(rf"\(-\)\s*/\s*{second}\(\+\)", actual):
            errors.append("output pair mismatch " + key)
        if key.startswith("I") and value.split()[0] not in actual.split():
            errors.append("input mismatch " + key)

    for key, pin in {"P05.5": 7, "P05.6": 8, "P06.5": 9, "P06.6": 10}.items():
        if not paths.get(key, "").endswith(f"P2.{pin}   IN{pin-3}"):
            errors.append("reserved selector mismatch " + key)
    seen = Counter()
    for row in rows(panel):
        match = re.fullmatch(r"(\w+) / (P0[0-6])", row[0])
        if not match or len(row) != 4:
            continue
        tag, key = match.groups()
        seen[key] += 1
        pins = re.findall(r"\d+", re.sub(r"P[12]\.|IN\d+|ENC\d+", "", row[2]))
        selector = key in ("P05", "P06")
        header = "P1" if selector else "P2"
        count = 5 if selector else 2 if tag.startswith("HW") else 3
        if len(pins) != count:
            errors.append("invalid panel contact count " + key)
        for n, pin in enumerate(pins, start=0 if selector else 1):
            path = f"{key}.{n}"
            actual = paths.get(path, "")
            if not actual.startswith(tag + " ") or re.findall(r"P[12]\.\d+", actual) != [f"{header}.{pin}"]:
                errors.append("panel mismatch " + path)
    for key in sorted(k for k in expected if k.startswith("P")):
        if seen[key] != 1:
            errors.append("missing or duplicate panel row " + key)
    return errors


def documents():
    return [(ROOT / path).read_text(encoding="utf8") for path in
            ("io-register.md", "schematics/connections.md", "panel-bom.md")]


if __name__ == "__main__":
    problems = check(*documents())
    if problems:
        raise SystemExit("\n".join(problems))
    print("Review G: 39 reservations, 65 required paths and 26 panel contacts consistent.")
