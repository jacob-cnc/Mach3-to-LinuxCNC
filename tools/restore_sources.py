"""Restore paired source archives or one integrated review ZIP into a new folder using a trusted inventory digest."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import ntpath
import os
from pathlib import Path, PureWindowsPath
import shutil
from zipfile import BadZipFile, ZipFile

from check_restore import permissions, verify
from release_inventory import verify_zip


def invalid_part(part):
    """Keep archives portable to Windows even when restoring on Linux."""
    if not part or part.endswith((" ", ".")) or any(
            ord(c) < 32 or c in '<>:"|?*' for c in part):
        return True
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(part)
    return PureWindowsPath(part).is_reserved()  # Python 3.11 and 3.12


def restore(inventory, digest, main_zip, gui_zip, destination):
    raw = inventory.read_bytes()
    if sha256(raw).hexdigest() != digest.lower():
        raise ValueError("Inventory digest mismatch")
    report = json.loads(raw)
    if gui_zip is None:
        if report["physical_release"] is not False:
            raise ValueError("Expected engineering review inventory")
        sources = {"review": (main_zip, report["files"], report["archive_sha256"])}
        return extract(sources, destination, combined=True)
    if report["schema"] != 1:
        raise ValueError("Unsupported inventory version")
    return extract({role: (path, report[role]["files"], None)
                    for role, path in (("main", main_zip), ("gui", gui_zip))}, destination)


def extract(inputs, destination, *, combined=False):
    with ExitStack() as stack:
        sources = {}
        for role, (path, files, archive_hash) in inputs.items():
            if not files:
                raise ValueError(f"Empty {role} inventory")
            for name, entry in files.items():
                if ("\\" in name
                        or any(invalid_part(part) for part in name.split("/"))):
                    raise ValueError(f"Invalid inventory path {name}")
                permissions(entry["mode"])
            stream = stack.enter_context(path.open("rb"))
            if combined:
                digest = sha256()
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
                if digest.hexdigest() != archive_hash:
                    raise ValueError("Integrated ZIP digest mismatch")
                stream.seek(0)
            verify_zip(stream, files)
            sources[role] = stack.enter_context(ZipFile(stream))

        # Do not touch an earlier restore. Only materialize inventory files,
        # never archive-supplied directory entries, links or permission bits.
        destination.mkdir(mode=0o700)
        counts = {}
        for role, archive in sources.items():
            root = destination if combined else destination / role
            files = inputs[role][1]
            for name, entry in files.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as src, target.open("xb") as out:
                    shutil.copyfileobj(src, out)
                if os.name == "posix":
                    target.chmod(permissions(entry["mode"]))
            counts[role] = verify(root, files)
        return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("main_zip", type=Path)
    parser.add_argument("gui_zip", type=Path, nargs="?", help="Omit for an integrated review ZIP")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--sha256", required=True, help="Independently retained inventory hash")
    args = parser.parse_args()
    try:
        counts = restore(args.inventory, args.sha256, args.main_zip, args.gui_zip, args.destination)
    except (KeyError, OSError, ValueError, TypeError, BadZipFile) as exc:
        parser.error(str(exc))
    summary = " and ".join(f"{n} {role}" for role, n in counts.items())
    print(f"Verified {summary} files in {args.destination}")
