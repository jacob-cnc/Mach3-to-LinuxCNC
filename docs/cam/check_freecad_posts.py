"""Compare unmodified offline FreeCAD trial outputs using a trusted GUI checkout."""
import hashlib
import json
from pathlib import Path
import re
import sys


def check_drills(lines, code):
    """Read this fixture's expanded absolute moves, including modal X/Y."""
    section = lines[lines.index("(Begin Drilling)"):lines.index("(Outside)")]
    factor = 25.4 if code == "G20" else 1
    position = {}
    hits = []
    for line in section:
        if line.startswith("M6 "):
            break
        if not line.startswith(("G0 ", "G1 ")):
            continue
        words = {k: float(v) * factor for k, v in re.findall(r"([XYZ])(-?[0-9.]+)", line)}
        if "X" in words or "Y" in words:
            assert position["Z"] >= 2.9999
        position.update(words)
        if position["Z"] < 0:
            assert line.startswith("G1 ") and set(words) == {"Z"}
            assert abs(position["Z"] + 6.35) < 0.00002
            hits.append((round(position["X"], 4), round(position["Y"], 4)))
    assert sorted(hits) == [(x, y) for x in (-28.575, 28.575) for y in (-15.875, 15.875)]
    assert abs(position["Z"] - 5) < 0.00002


def compare(folder, scan, profile="stock"):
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
                if profile == "stock":
                    assert sum(s.startswith("G81 ") for s in lines) == 4
                else:
                    assert not any(s.startswith("G81 ") for s in lines)
                    check_drills(lines, code)
                if profile == "generic":
                    assert lines[-2:] == ["M5", "M2"]
                    commands = [s for s in lines if s and not s.startswith("(")]
                    for i, line in enumerate(commands):
                        if line.startswith("M6 T"):
                            assert commands[i-1] == "M5" and commands[i+1] == "G43 H" + line[4:]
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
                assert abs(min(values) + depth) < 0.000002
                result = scan(text, {1, 2})
                report[path.name] = dict(sha256=hashlib.sha256(raw).hexdigest(),
                                         lines=len(lines), subset_ok=result.ok,
                                         max_word_delta_vs_mm_source=round(max(deltas), 8),
                                         reasons=sorted({reason for _, reason in result.problems}))
    return report


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[2]).resolve()))
    from machine.program_subset import scan

    profile = sys.argv[3] if len(sys.argv) > 3 else "stock"
    if profile not in ("stock", "precision", "generic") or not __debug__:
        raise ValueError("Use stock, precision or generic with assertions enabled")
    print(json.dumps(compare(Path(sys.argv[1]), scan, profile), indent=2))
