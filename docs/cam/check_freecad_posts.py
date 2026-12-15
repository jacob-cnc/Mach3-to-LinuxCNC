"""Compare unmodified offline FreeCAD trial outputs using a trusted GUI checkout."""
import hashlib
import json
from pathlib import Path
import re
import sys


def compare(folder, scan):
    report = {}
    baseline = {}
    for code in ("G20", "G21"):
        for source in ("mm", "inch"):
            for revision in (1, 2):
                path = folder / f"plate-{source}-v{revision}-{code}.txt"
                raw = path.read_bytes()
                text = raw.decode("utf8")
                lines = text.splitlines()
                assert [s for s in lines if s in ("G20", "G21")] == [code]
                assert [s for s in lines if s.startswith("M6 ")] == ["M6 T1", "M6 T2", "M6 T1"]
                assert "G54" in lines
                assert sum(s.startswith("G81 ") for s in lines) == 4
                body = lines[lines.index("(TrialPocket)"):]
                suffix = body[body.index("M6 T2"):]
                assert suffix == baseline.setdefault((code, source), suffix), path
                reference = baseline.setdefault((code, revision), body)
                assert len(reference) == len(body)
                pattern = r"(?<=[XYZIJF])-?[0-9.]+"
                deltas = []
                for a, b in zip(reference, body):
                    assert re.sub(pattern, "", a) == re.sub(pattern, "", b)
                    deltas.extend(abs(float(x) - float(y)) for x, y in
                                  zip(re.findall(pattern, a), re.findall(pattern, b), strict=True))
                depth = ((0.125, 0.15) if code == "G20" else (3.175, 3.81))[revision - 1]
                values = [float(z) for s in body[:body.index("M6 T2")]
                          for z in re.findall(r"\bZ(-?[0-9.]+)", s)]
                assert min(values) == -depth
                result = scan(text, {1, 2})
                report[path.name] = dict(sha256=hashlib.sha256(raw).hexdigest(),
                                         lines=len(lines), subset_ok=result.ok,
                                         max_word_delta_vs_mm_source=round(max(deltas), 8),
                                         reasons=sorted({reason for _, reason in result.problems}))
    return report


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[2]).resolve()))
    from machine.program_subset import scan

    print(json.dumps(compare(Path(sys.argv[1]), scan), indent=2))
