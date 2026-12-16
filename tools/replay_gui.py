"""Rebuild a reviewed GUI tree in a private Git index without changing branches."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile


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
        if role == "tree" and rows[-1][0] != "patch" and len(rows) != 1:
            raise ValueError("Expected at least one new patch before a checkpoint")
        seen.add(oid)
        rows.append((role, oid))
    if not rows or rows[-1][0] != "tree":
        raise ValueError("Missing final tree checkpoint")
    return rows


def verify_copy(folder, archive):
    """Compare regular file names and bytes, independent of archive timestamps."""
    expected = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        for item in source.infolist():
            if item.is_dir():
                continue
            if item.filename in expected or (item.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"Duplicate or linked entry {item.filename}")
            expected[item.filename] = hashlib.sha256(source.read(item)).digest()

    def visit(path):
        if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 0x400:
            raise ValueError(f"Linked path {path}")
        if path.is_dir():
            for child in path.iterdir():
                visit(child)
            return
        name = path.relative_to(folder).as_posix()
        if not path.is_file() or name not in expected:
            raise ValueError(f"Unexpected file {name}")
        if hashlib.sha256(path.read_bytes()).digest() != expected.pop(name):
            raise ValueError(f"Changed file {name}")

    count = len(expected)
    visit(folder)
    if expected:
        raise ValueError(f"Missing file {min(expected)}")
    print(f"Matched {count} extracted file names and SHA-256 digests")


def replay(root, text, verify=None):
    rows = parse(text)
    with tempfile.TemporaryDirectory() as tmp:
        # Git for Windows rejects the extended drive prefix in GIT_INDEX_FILE.
        # Only shorten it when both spellings identify our private directory.
        if os.name == "nt" and re.match(r"^\\\\\?\\[A-Za-z]:\\", tmp):
            if not os.path.samefile(tmp, tmp[4:]):
                raise ValueError("Ambiguous temporary Git directory")
            tmp = tmp[4:]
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
        if verify is not None:
            verify_copy(verify, git("archive", "--format=zip", tree))
        return tree


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=ROOT / "agent-sync/gui-review.txt")
    parser.add_argument("--verify-copy", type=Path, help="compare a separate extracted GUI directory")
    args = parser.parse_args()
    try:
        replay(ROOT, args.queue.read_text(encoding="ascii"), args.verify_copy)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
