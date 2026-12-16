"""Offline sensitivity trial for the pinned offsetSmoothing tessellator."""
import json
from pathlib import Path
import sys

from grid_review import ROOT, compare, trial

EXPRESSION = "Math.ceil(Math.abs(sweep) / arcStep)"
OUTPUT = "JSON.stringify(rows)"


def diagnostic(bundle, snap):
    if bundle.count(EXPRESSION) != 1 or bundle.count(OUTPUT) != 1:
        raise ValueError("Unexpected tessellator or output")
    prefix = bundle.split(EXPRESSION)[0]
    if "function tessellateArc(" not in prefix[-250:]:
        raise ValueError("Unexpected arc function")
    # Record only values whose ceiling changes under the diagnostic rule.
    probe = """
const roundProbe = new Map();
function countSteps(q) {
  const near = Math.round(q);
  if (near > 0 && q > near && q - near <= 1e-12) {
    roundProbe.set(q, (roundProbe.get(q) ?? 0) + 1);
    if (SNAP_ENABLED) return near;
  }
  return Math.ceil(q);
}
"""
    return (probe.replace("SNAP_ENABLED", json.dumps(snap))
            + bundle.replace(EXPRESSION, "countSteps(Math.abs(sweep) / arcStep)")
            .replace(OUTPUT, "JSON.stringify({rows, ratios:[...roundProbe.entries()]})"))


def review(bundle):
    prior = json.loads((ROOT / "grid.json").read_text(encoding="utf8"))
    result = []
    for snap in (False, True):
        instrumented = diagnostic(bundle, snap)
        for variant in ("default", "straight"):
            mm = trial(instrumented, "mm", variant=variant)
            for grid in (False, True):
                inch = trial(instrumented, "inch", grid=grid, variant=variant)
                pockets = []
                for a, b in zip(mm["rows"], inch["rows"], strict=True):
                    if (a["kind"], a["revision"]) != (b["kind"], b["revision"]):
                        raise ValueError("Mismatched operations")
                    if a["kind"] != "pocket":
                        continue
                    raw = [len(a["raw"]), len(b["raw"]), compare(a["raw"], b["raw"])]
                    merged = [len(a["result"]), len(b["result"]), compare(a["result"], b["result"])]
                    if not snap and variant == "default":
                        ref = next(r for r in prior if r["grid"] == grid and not r["cap"]
                                   and r["operation"] == "pocket" and r["revision"] == a["revision"])
                        if raw != ref["raw"] or merged != ref["result"]:
                            raise ValueError("Baseline changed")
                    pockets.append(dict(revision=a["revision"], raw=raw, merged=merged))
                if [p["revision"] for p in pockets] != [1, 2]:
                    raise ValueError("Expected both pockets")
                result.append(dict(snap=snap, links=variant, matched_grid=grid, pockets=pockets,
                                   mm_ratios=mm["ratios"], inch_ratios=inch["ratios"]))
    return result


if __name__ == "__main__":
    for_report = review(Path(sys.argv[1]).read_text(encoding="utf8"))
    print("[\n  " + ",\n  ".join(json.dumps(row) for row in for_report) + "\n]")
