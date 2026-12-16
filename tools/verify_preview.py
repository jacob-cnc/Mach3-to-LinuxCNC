"""Read-only SHA-256 check for an extracted Windows offline preview."""
import hashlib
from pathlib import Path
import sys


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(root):
    # Windows can silently skip a deep file when a relative path exceeds MAX_PATH.
    root = root.resolve(strict=True)
    rows = []
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix()):
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unexpected link {path}")
        if path.is_file() and path != root / "SHA256SUMS":
            rows.append(f"{digest(path)}  {path.relative_to(root).as_posix()}\n")
    return "".join(rows)


def verify(root):
    expected = (root / "SHA256SUMS").read_text(encoding="utf8")
    actual = inventory(root)
    if not expected or expected != actual:
        raise ValueError("Preview contents differ. Extract the original archive into a fresh folder.")
    print(f"Matched {len(actual.splitlines())} preview files")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -B verify_preview.py PREVIEW_FOLDER")
    verify(Path(sys.argv[1]))
