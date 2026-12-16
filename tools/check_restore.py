"""Compare a restored integrated review or paired main and GUI folders with their inventory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat


def permissions(mode):
    return {"100644": 0o644, "100755": 0o755}[mode]


def check_mode(name, actual, mode):
    if stat.S_IMODE(actual) != permissions(mode):
        raise ValueError(f"POSIX mode mismatch {name}: got {stat.S_IMODE(actual):04o}, "
                         f"expected {permissions(mode):04o}")


def verify(folder, expected):
    if not expected or not folder.is_dir():
        raise ValueError("Need an extracted directory and a nonempty file inventory")
    pending = [folder]
    seen = set()
    while pending:
        path = pending.pop()
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"Linked entry {path}")
        if stat.S_ISDIR(info.st_mode):
            pending.extend(path.iterdir())
            continue
        name = path.relative_to(folder).as_posix()
        if not stat.S_ISREG(info.st_mode) or name not in expected:
            raise ValueError(f"Unexpected entry {name}")
        if info.st_nlink > 1:
            raise ValueError(f"Hard link in restore: {name} has {info.st_nlink} names")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if info.st_size != expected[name]["size"] or digest.hexdigest() != expected[name]["sha256"]:
            raise ValueError(f"Changed file {name}")
        if os.name == "posix":
            check_mode(name, info.st_mode, expected[name]["mode"])
        seen.add(name)
    missing = expected.keys() - seen
    if missing:
        raise ValueError(f"Missing files {sorted(missing)[:5]}")
    return len(seen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("main", type=Path)
    parser.add_argument("gui", type=Path, nargs="?", help="Omit for an integrated review")
    parser.add_argument("--sha256", help="Trusted inventory digest, required for integrated reviews")
    args = parser.parse_args()
    try:
        raw = args.inventory.read_bytes()
        if args.sha256 is not None and hashlib.sha256(raw).hexdigest() != args.sha256.lower():
            raise ValueError("Inventory digest mismatch")
        report = json.loads(raw)
        if args.gui is None:
            if args.sha256 is None or not isinstance(report, dict) or report.get("physical_release") is not False:
                raise ValueError("Provide an engineering review inventory and --sha256 or both folders")
            count = verify(args.main, report["files"])
            print("review", report["tree"], count, "restored files match")
            return
        if report["schema"] != 1:
            raise ValueError("Unsupported inventory version")
        for role in ("main", "gui"):
            tree = report[role]
            count = verify(getattr(args, role), tree["files"])
            print(role, tree["commit"], count, "restored files match")
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
