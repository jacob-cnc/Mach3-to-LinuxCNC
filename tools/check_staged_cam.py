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


def compare_digest(report, actual):
    digest = report["files"]["reconciled"]["sha256"]
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid reconciled SHA-256")
    if not isinstance(actual, str) or not re.fullmatch("[0-9a-fA-F]{64}", actual):
        raise ValueError("Expected all 64 hexadecimal characters from Run")
    actual = actual.lower()
    return dict(expected=digest, actual=actual, matches=digest == actual)


def compare(report, staged):
    data = staged.read_bytes()
    if not data:
        raise ValueError("Empty staged program")
    return compare_digest(report, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("staged", type=Path, nargs="?")
    selection.add_argument("--run-sha256", help="Digest copied from Run for the original program")
    parser.add_argument("--revisions", type=Path, nargs=5,
                        metavar=("SOURCE", "ORIGINAL", "EDITED", "REGENERATED", "RECONCILED"))
    args = parser.parse_args()
    try:
        report = read_report(args.review)
        if args.revisions:
            verify_revisions(report, *args.revisions)
        if args.run_sha256 is None:
            result = compare(report, args.staged)
        else:
            result = compare_digest(report, args.run_sha256)
            result["source"] = "supplied digest only"
        result["revisions_verified"] = bool(args.revisions)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["matches"] else 1)
