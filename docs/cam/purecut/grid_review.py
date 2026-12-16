"""Run trusted offline geometry bundles in temporary files. No post or dispatch."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
GRID = "var DEFAULT_CLIPPER_SCALE = 1e4;"
CAP = " = DEFAULT_CLIPPER_SCALE * 0.01;"


def trial(bundle, unit, grid=False, cap=False, variant="default"):
    if bundle.count(GRID) != 1 or bundle.count(CAP) != 2:
        raise ValueError("Unexpected bundle constants")
    if grid:
        bundle = bundle.replace(GRID, "var DEFAULT_CLIPPER_SCALE = 254000;")
    if cap:
        bundle = bundle.replace(CAP, " = DEFAULT_CLIPPER_SCALE * (0.01 / 25.4);")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "probe.mjs"
        path.write_text(bundle, encoding="utf8")
        return json.loads(subprocess.check_output(["node", path, ROOT / "controlled", unit, variant]))


def compare(a, b):
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x[0] != y[0] or any(abs(p-q) > 1e-6 for p, q in zip(x[1:], y[1:], strict=True)):
            return i
    return None if len(a) == len(b) else min(len(a), len(b)) + 1


def review(bundle):
    baseline = trial(bundle, "mm")
    prior = json.loads((ROOT / "stages.json").read_text(encoding="utf8"))["moves"]
    report = []
    for grid, cap in [(False, False), (False, True), (True, False), (True, True)]:
        sample = trial(bundle, "inch", grid, cap)
        if not cap:
            default_cap_reference = sample
        for a, b, ref in zip(baseline, sample, prior, strict=True):
            key = (ref["revision"], ref["operation"])
            if any((row["revision"], row["kind"]) != key for row in (a, b)):
                raise ValueError("Changed operation order")
            entry = dict(grid=grid, cap=cap, revision=key[0], operation=key[1])
            for stage in ("raw", "result"):
                left, right = a[stage], b[stage]
                entry[stage] = [len(left), len(right), compare(left, right)]
            if cap:
                base = next(x for x in default_cap_reference if (x["revision"], x["kind"]) == key)
                entry["same_as_default_cap"] = all(base[s] == b[s] for s in ("raw", "result"))
            if not grid and not cap and entry["result"] != [
                    ref[k] for k in ("metricMoves", "inchMoves", "firstDifferentMove")]:
                raise ValueError("Baseline no longer matches stages.json")
            report.append(entry)
    return report


if __name__ == "__main__":
    print(json.dumps(review(Path(sys.argv[1]).read_text(encoding="utf8")), indent=2))
