"""Read-only P4.6 revision review. Never loads or executes a program."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path


def review(source, original, edited, regenerated, **metadata):
    paths = dict(source=source, original=original, edited=edited, regenerated=regenerated)
    if any(not str(v).strip() for v in metadata.values()):
        raise ValueError("Empty job metadata")
    seen = set()
    files, lines = {}, {}
    for role, path in paths.items():
        stat = path.stat()
        key = stat.st_dev, stat.st_ino
        if key in seen:
            raise ValueError("Keep each revision in a separate file")
        seen.add(key)
        data = path.read_bytes()
        if not data:
            raise ValueError(f"Empty {role}")
        files[role] = dict(name=path.name, sha256=hashlib.sha256(data).hexdigest())
        if role != "source":
            text = data.decode("utf-8-sig")
            if not text.strip() or "\x00" in text:
                raise ValueError(f"Expected text in {role}")
            lines[role] = text.splitlines()

    def delta(a, b):
        return list(difflib.unified_diff(lines[a], lines[b], a, b, lineterm=""))

    return dict(job=metadata, files=files,
                review_required=files["edited"]["sha256"] != files["regenerated"]["sha256"],
                operator_edits=delta("original", "edited"),
                cam_changes=delta("original", "regenerated"),
                replacing_edited=delta("edited", "regenerated"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "original", "edited", "regenerated"):
        parser.add_argument(key, type=Path)
    for key in ("job", "origin", "tools", "post"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--units", choices=("inch", "mm"), required=True)
    try:
        result = review(**vars(parser.parse_args()))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(result["review_required"])


if __name__ == "__main__":
    raise SystemExit(main())
