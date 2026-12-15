"""Compare posted motion counts and pocket entries for this PureCutCNC fixture only."""
from collections import Counter
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def summarize(path):
    text = path.read_text(encoding="utf8")
    factor = 25.4 if "G20" in text.splitlines() else 1
    header, pocket, drill, outside = text.split("( Operation ")
    rows = []
    for section in (pocket, drill, outside):
        counts = Counter(re.findall(r"^(G[0123]) ", section, re.M))
        rows.append([counts[g] for g in ("G0", "G1", "G2", "G3")])
    # The selected plunge strategy uses a rapid retract before each depth.
    entries = []
    rapid = False
    for line in pocket.splitlines():
        if line.startswith("G0 "):
            rapid = True
        elif line.startswith(("G1 ", "G2 ", "G3 ")):
            if rapid:
                z = re.search(r" Z(-[0-9.]+)", line)
                if not z:
                    raise ValueError("Expected a direct plunge after the rapid")
                entries.append(round(float(z[1]) * factor, 4))
            rapid = False
    return rows, entries


def main():
    for version in (1, 2):
        summaries = [summarize(ROOT / "controlled" / f"plate-mm-v{version}-{unit}-expanded.txt")
                     for unit in ("G20", "G21")]
        (inch, a), (mm, b) = summaries
        delta = [sum(i) - sum(m) for i, m in zip(inch, mm)]
        if a != b or len(a) != version or len(set(a)) != version:
            raise ValueError(f"Review pocket depths for v{version}: {a} versus {b}")
        print(json.dumps(dict(version=version, G20=inch, G21=mm,
                              extra_inch_blocks=delta, pocket_entries_mm=a)))


if __name__ == "__main__":
    main()
