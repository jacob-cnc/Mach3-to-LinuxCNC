"""Check a saved standalone CAM report against this checkout's 28 exact inputs."""
import argparse
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import re

CAM = Path(__file__).resolve().parents[1] / "docs/cam"
PAIR = r"(-?[0-9]+\.[0-9]{4})\.\.(-?[0-9]+\.[0-9]{4})"
ROW = re.compile(
    r"## ([^\n]+): PASS\n- input SHA-256: ([a-f0-9]{64})\n"
    r"- interpreter: ([1-9][0-9]*) moves \| machine X " + PAIR + " Y " + PAIR + " Z " + PAIR +
    r"\n- travel and arc bounds: inside travel\n- subset: Inside the accepted SIM subset"
)


def inputs():
    expected = set()
    for folder, count in (("freecad/generic", 8), ("purecut/controlled", 4),
                          ("freecad/reconciled", 8), ("freecad/reconciled/windows", 8)):
        files = list((CAM / folder).glob("*.txt"))
        if len(files) != count:
            raise ValueError(f"expected {count} fixtures in {folder}")
        for path in files:
            identity = path.name, sha256(path.read_bytes()).hexdigest()
            if identity in expected:
                raise ValueError(f"indistinguishable fixtures for {path.name}")
            expected.add(identity)
    return expected


def verify(report):
    remaining = inputs()
    motion = {}
    for index, block in enumerate(report.strip("\n").split("\n\n"), 1):
        match = ROW.fullmatch(block)
        if not match:
            raise ValueError(f"row {index} blocked, malformed or incomplete")
        name, digest, moves, *values = match.groups()
        if (name, digest) not in remaining:
            raise ValueError(f"row {index} unexpected or repeated input {name} {digest}")
        remaining.remove((name, digest))
        bounds = tuple(Decimal(x) for x in values)
        if any(lo > hi for lo, hi in zip(bounds[::2], bounds[1::2])):
            raise ValueError(f"row {index} reversed extents")
        # Only a comment and line endings differ among same-name FreeCAD inputs.
        result = moves, bounds
        if motion.setdefault(name, result) != result:
            raise ValueError(f"move count or reported extents changed for {name}")
    if remaining:
        raise ValueError(f"missing {len(remaining)} inputs, including {min(remaining)}")
    return motion


def compare(report, baseline):
    current = verify(report)
    previous = verify(baseline)
    differences = [
        f"{name}: {previous[name]} -> {current[name]}"
        for name in sorted(current) if current[name] != previous[name]
    ]
    if differences:
        raise ValueError("motion differs from baseline\n" + "\n".join(differences))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--baseline", type=Path, help="compare against another complete report")
    args = parser.parse_args()
    try:
        report = args.report.read_text(encoding="utf-8")
        if args.baseline:
            compare(report, args.baseline.read_text(encoding="utf-8"))
            print("Baseline move counts and printed XYZ bounds match for all 28 inputs.")
        else:
            verify(report)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("Matched 28 passing rows and consistent FreeCAD move counts and printed extents.")
