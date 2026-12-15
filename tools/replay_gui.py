"""Rebuild a reviewed GUI tree in a private Git index without changing branches."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def parse(text):
    rows = []
    seen = set()
    for line in text.splitlines():
        if not re.fullmatch(r"(base|patch|tree) [0-9a-f]{40}", line):
            raise ValueError(f"Invalid review entry {line!r}")
        role, oid = line.split()
        if (role == "base") != (not rows) or oid in seen:
            raise ValueError(f"Unexpected or repeated entry {line}")
        if role == "tree" and rows[-1][0] != "patch":
            raise ValueError("Expected at least one new patch before a checkpoint")
        seen.add(oid)
        rows.append((role, oid))
    if not rows or rows[-1][0] != "tree":
        raise ValueError("Missing final tree checkpoint")
    return rows


def replay(root, text):
    rows = parse(text)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))

        def git(*args, data=None):
            result = subprocess.run(["git", "--no-replace-objects", "-c", "core.autocrlf=false",
                                     *args], input=data, capture_output=True, cwd=root, env=env)
            if result.returncode:
                raise ValueError(f"{args[0]} failed: {result.stderr.decode(errors='replace')}")
            return result.stdout

        base = rows[0][1]
        git("read-tree", base + "^{commit}")
        count = 0
        for role, oid in rows[1:]:
            if role == "tree":
                tree = git("write-tree").decode().strip()
                if tree != oid:
                    raise ValueError(f"After {count} proposals expected {oid}, got {tree}")
                print(f"{count} proposals matched {tree}")
                continue
            try:
                lineage = git("rev-list", "--parents", "-n", "1", oid).decode().split()
                if len(lineage) != 2 or lineage[0] != oid:
                    raise ValueError("Expected one non-merge commit with history")
                delta = git("diff", "--no-ext-diff", "--no-textconv", "--binary",
                            "--full-index", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/",
                            lineage[1], oid, "--")
                git("apply", "--cached", "--3way", "-", data=delta)
            except ValueError as exc:
                raise ValueError(f"Proposal {oid} could not be replayed: {exc}") from exc
            count += 1
        git("diff", "--cached", "--check", base, "--")
        return tree


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=ROOT / "agent-sync/gui-review.txt")
    args = parser.parse_args()
    try:
        replay(ROOT, args.queue.read_text(encoding="ascii"))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
