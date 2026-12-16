"""Compare the selected copy to a previously saved, trusted CAM review."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from cam_review import review


def read_report(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate review field {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def verify_revisions(report, source, original, edited, regenerated, reconciled):
    """Replay the recorded comparison from five independently supplied paths."""
    job = report["job"]
    if (not isinstance(job, dict) or set(job) != {"job", "origin", "tools", "post", "units"}
            or not all(isinstance(v, str) and v.strip() for v in job.values())
            or job["units"] not in ("inch", "mm")):
        raise ValueError("Expected complete CAM job metadata")
    rebuilt = review(source, original, edited, regenerated, reconciled=reconciled, **job)
    if type(report.get("review_required")) is not bool or report != rebuilt:
        raise ValueError("Retained revisions do not reproduce the saved review")


def compare(report, staged):
    digest = report["files"]["reconciled"]["sha256"]
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid reconciled SHA-256")
    data = staged.read_bytes()
    if not data:
        raise ValueError("Empty staged program")
    actual = hashlib.sha256(data).hexdigest()
    return dict(expected=digest, actual=actual, matches=digest == actual)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("staged", type=Path)
    parser.add_argument("--revisions", type=Path, nargs=5,
                        metavar=("SOURCE", "ORIGINAL", "EDITED", "REGENERATED", "RECONCILED"))
    args = parser.parse_args()
    try:
        report = read_report(args.review)
        if args.revisions:
            verify_revisions(report, *args.revisions)
        result = compare(report, args.staged)
        result["revisions_verified"] = bool(args.revisions)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["matches"] else 1)
