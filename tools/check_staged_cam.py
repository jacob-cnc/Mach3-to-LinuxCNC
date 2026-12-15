"""Compare the selected copy to a previously saved, trusted CAM review."""
import argparse
import hashlib
import json
from pathlib import Path
import re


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
    args = parser.parse_args()
    try:
        result = compare(json.loads(args.review.read_text(encoding="utf-8-sig")), args.staged)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["matches"] else 1)
