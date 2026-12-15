"""Restore two source archives into a new folder using a trusted inventory digest."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
from zipfile import BadZipFile, ZipFile

from check_restore import verify
from release_inventory import verify_zip


def permissions(mode):
    return {"100644": 0o644, "100755": 0o755}[mode]


def restore(inventory, digest, main_zip, gui_zip, destination):
    raw = inventory.read_bytes()
    if sha256(raw).hexdigest() != digest.lower():
        raise ValueError("Inventory digest mismatch")
    report = json.loads(raw)
    if report["schema"] != 1:
        raise ValueError("Unsupported inventory version")
    with ExitStack() as stack:
        sources = {}
        for role, path in (("main", main_zip), ("gui", gui_zip)):
            files = report[role]["files"]
            if not files:
                raise ValueError(f"Empty {role} inventory")
            for name, entry in files.items():
                if ("\\" in name or ":" in name or PureWindowsPath(name).is_reserved()
                        or any(part in ("", ".", "..") for part in name.split("/"))):
                    raise ValueError(f"Invalid inventory path {name}")
                permissions(entry["mode"])
            stream = stack.enter_context(path.open("rb"))
            verify_zip(stream, files)
            sources[role] = stack.enter_context(ZipFile(stream))

        # Do not touch an earlier restore. Only materialize inventory files,
        # never archive-supplied directory entries, links or permission bits.
        destination.mkdir(mode=0o700)
        for role, archive in sources.items():
            root = destination / role
            for name, entry in report[role]["files"].items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as src, target.open("xb") as out:
                    shutil.copyfileobj(src, out)
                if os.name == "posix":
                    target.chmod(permissions(entry["mode"]))
        return {role: verify(destination / role, report[role]["files"]) for role in sources}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("main_zip", type=Path)
    parser.add_argument("gui_zip", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--sha256", required=True, help="Independently retained inventory hash")
    args = parser.parse_args()
    try:
        counts = restore(args.inventory, args.sha256, args.main_zip, args.gui_zip, args.destination)
    except (KeyError, OSError, ValueError, TypeError, BadZipFile) as exc:
        parser.error(str(exc))
    print(f"Verified {counts['main']} main and {counts['gui']} GUI files in {args.destination}")
