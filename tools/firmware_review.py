"""P2.2 offline comparison of saved 7I95 pin reports. No device access."""
import argparse
from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "reference/mesa/7i95t"
REGISTER = ROOT / "docs/hardware/io-register.md"
HASHES = {
    "pin": "5f28b4159a0a10b42dd287d61425c32b9fc6765b4503ab86b517472bf0d2cff8",
    "bin": "0bb785ef9435f9fcfeb309228bdacd4663e9c23e0d9fbe5c158568813fd06db1",
}


def candidate():
    for suffix, expected in HASHES.items():
        data = (REF / ("7i95t_1pwmd." + suffix)).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Reference {suffix} digest differs from firmware.md")
        if suffix == "pin":
            report = data.decode("ascii")
    return report


def parse(text):
    if re.findall(r"BoardName\s*:\s*(\S+)", text) != ["MESA7I95"]:
        raise ValueError("Expected one MESA7I95 report")
    modules, pins = {}, {}
    for line in text.splitlines():
        count = re.fullmatch(r"\s*There are (\d+) of (\w+) in configuration\s*", line)
        if count:
            number, name = count.groups()
            if name in modules:
                raise ValueError(f"Duplicate module {name}")
            modules[name] = int(number)
        if "IOPort" not in line or "Module:" in line or count:
            continue
        row = re.fullmatch(r"\s*(.+?)\s+(\d+)\s+IOPort\s+(.+?)\s*", line)
        if not row:
            raise ValueError(f"Unrecognized IOPort record {line}")
        terminal, index, function = row.groups()
        index = int(index)
        if index in pins:
            raise ValueError(f"Duplicate I/O {index}")
        pins[index] = ("".join(terminal.split()), *function.split())
    if set(pins) != set(range(58)):
        raise ValueError("Expected I/O 0 through 57 exactly once")
    return modules, pins


def compare(expected, observed):
    modules, pins = parse(expected)
    other, actual = parse(observed)
    errors = [f"I/O {i} expected {' '.join(row)}, found {' '.join(actual[i])}"
              for i, row in sorted(pins.items()) if actual[i] != row]
    errors.extend(f"{name} expected {modules.get(name)}, found {other.get(name)}"
                  for name in sorted(modules.keys() | other.keys()) if modules.get(name) != other.get(name))
    if errors:
        raise ValueError("\n".join(errors))


def check_register(report, register):
    modules, pins = parse(report)
    expected = {}
    steps = set()
    for terminal, *function in pins.values():
        if function[0] not in ("StepGen", "PWM", "SSR") or terminal.startswith("Internal"):
            continue
        module, channel, role, direction = function
        if direction != "(Out)":
            raise ValueError(f"Wrong direction at {terminal}")
        pair = terminal.replace("-", ".").replace(",", "/")
        n = int(channel)
        if module == "StepGen":
            kind = {"Step/Table1": "step", "Dir/Table2": "dir"}[role]
            steps.add((n, kind))
            if n >= 3:
                continue
            key = f"M{2*n + 1 + (kind == 'dir'):02}"
            route = f"SG{n} {kind} {pair}"
        elif module == "PWM":
            key, label = {"PWM": ("S01", ""), "Dir": ("S02", " DIR")}[role]
            route = f"PWM{n}{label} {pair}"
        else:
            output = int(role.removeprefix("Out-"))
            key, route = f"O{output:02}", f"OUT{output} {pair}"
        if key in expected:
            raise ValueError(f"Repeated route {key}")
        expected[key] = route
    if modules["StepGen"] != 6 or steps != {(n, k) for n in range(5) for k in ("step", "dir")}:
        raise ValueError("Expected five routed StepGen pairs among six instances")
    if len(expected) != 14:
        raise ValueError("Expected fourteen register routes")
    found = set()
    for line in register.splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 7 or cells[0] not in expected:
            continue
        key = cells[0]
        if key in found or cells[3:5] != ["OUT", expected[key]]:
            raise ValueError(f"Check {key} against {expected[key]}")
        found.add(key)
    if found != expected.keys():
        raise ValueError(f"Missing register rows {sorted(expected.keys() - found)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="saved report in the supplied .pin layout")
    args = parser.parse_args()
    try:
        reference = candidate()
        check_register(reference, REGISTER.read_text(encoding="utf8"))
        print("Candidate hashes and 14 register routes matched. StepGen 0-2 assigned, 3-4 spare.")
        if args.report:
            compare(reference, args.report.read_text(encoding="utf8"))
            print("Saved module counts and 58 I/O records matched the candidate.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
