"""Offline comparison of the controlled and depth-boundary PureCutCNC trials."""
from pathlib import Path
import hashlib
import json
import re
import sys


def check(folder, scan):
    records = json.loads((folder / "report.json").read_text())
    assert len(records) == 16
    bodies, tails, results = {}, {}, {}
    for row in records:
        name = row["file"]
        _, source, revision, code, profile = Path(name).stem.split("-")
        raw = (folder / name).read_bytes()
        text = raw.decode("utf8")
        lines = text.splitlines()
        assert not row["warnings"]
        assert [s for s in lines if s.startswith("M6 ")] == ["M6 T1", "M6 T2", "M6 T1"]
        assert [s for s in lines if s.startswith("G43 ")] == ["G43 H1", "G43 H2", "G43 H1"]
        assert set(s for s in lines if s in ("G20", "G21")) == {code}
        assert "G54" in lines and lines[-2:] == ["M5", "M2"]
        header, pocket, holes, contour = text.split("( Operation ")
        body = (pocket, holes, contour)
        assert bodies.setdefault((revision, code, profile), body) == body
        assert tails.setdefault((source, code, profile), body[1:]) == body[1:]
        factor = 25.4 if code == "G20" else 1.0
        depths = [3.175 if revision == "v1" else 3.81, 6.35, 3.175]
        for op, depth in zip(row["operations"], depths, strict=True):
            assert op["count"] > 0
            bounds = op["bounds"]
            assert abs(bounds["minZ"] * factor - (12.7 - depth)) < 1e-6
            assert abs(bounds["maxZ"] * factor - 17.7) < 1e-6
        result = scan(text, {1, 2})
        info = dict(sha256=hashlib.sha256(raw).hexdigest(), subset_ok=result.ok,
                    reasons=sorted({reason for _, reason in result.problems}),
                    moves=[o["count"] for o in row["operations"]])
        if profile == "expanded":
            assert not any(s.startswith("G81") for s in lines)
            for section, depth in zip(body, depths, strict=True):
                zs = [float(v)*factor for v in re.findall(r"\bZ(-?[0-9.]+)", section)]
                assert abs(min(zs) + depth) < 0.00002
                assert abs(zs[-1] - 5) < 0.00002
            hits = re.findall(r"^G1 X(-?[0-9.]+) Y(-?[0-9.]+) Z(-?[0-9.]+)", holes, re.M)
            actual = sorted(tuple(round(float(v)*factor, 4) for v in hit) for hit in hits)
            assert actual == [(x, y, -6.35) for x in (-28.575, 28.575) for y in (-15.875, 15.875)]
            info["pocket_plunges_mm"] = [round(float(z)*factor, 5) for z in
                re.findall(r"^G1 .* Z(-[0-9.]+) F(?:3\.937008|100\.000000)$", pocket, re.M)]
            assert info["pocket_plunges_mm"]
        assert name not in results
        results[name] = info
    assert len(bodies) == 8 and len(tails) == 8
    return results


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    sys.path.insert(0, str(Path(sys.argv[2]).resolve()))
    from machine.program_subset import scan

    print(json.dumps(check(Path(sys.argv[1]), scan), indent=2))
