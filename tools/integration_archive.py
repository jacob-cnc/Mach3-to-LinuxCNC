"""Export a clean integration tree for review without touching either checkout."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZipInfo

from release_inventory import git, inventory, verify_zip


def restore_app(destination):
    """Bundle the builder's restore helpers for a target without a checkout."""
    path = destination / "restore.pyz"
    with ZipFile(path, "x") as app:
        for name in ("restore_sources.py", "release_inventory.py", "check_restore.py"):
            data = Path(__file__).with_name(name).read_bytes().replace(b"\r\n", b"\n")
            app.writestr(ZipInfo("__main__.py" if name == "restore_sources.py" else name), data)
    print("restore.pyz", sha256(path.read_bytes()).hexdigest())


def build(main, gui, destination):
    primary = inventory("main", main)
    app = inventory("gui", gui)
    left, right = primary["commit"], app["commit"]
    tree = git("merge-tree", "--write-tree", left, right).decode().strip()
    expected = {**app["files"], **primary["files"]}
    # Reject any divergent GUI edit hidden by a shared main path.
    base = git("merge-base", left, right).decode().strip()
    changed = set(git("diff", "--no-renames", "--name-only", "-z", base, right).decode().split("\0"))
    for name in changed & primary["files"].keys():
        if app["files"].get(name) != expected[name]:
            raise ValueError(f"Review differing shared file {name}")
    modes = {}
    for row in git("ls-tree", "-rz", tree).split(b"\0"):
        if row:
            head, name = row.decode().split("\t", 1)
            modes[name] = head.split()[0]
    if modes != {name: item["mode"] for name, item in expected.items()}:
        raise ValueError("Merged paths or file modes differ from source inventory")
    destination.mkdir()
    archive = destination / "unverified.tmp"
    stamp = max(int(git("show", "-s", "--format=%ct", oid)) for oid in (left, right))
    archive.write_bytes(git("-c", "core.autocrlf=false", "archive", "--format=zip",
                            f"--mtime=@{stamp}", tree))
    verify_zip(archive, expected)
    with ZipFile(archive) as z:
        for item in z.infolist():
            if not item.is_dir() and expected[item.filename]["mode"] == "100755":
                if not (item.external_attr >> 16 & 0o111):
                    raise ValueError(f"Lost executable mode for {item.filename}")
    record = dict(main=left, gui=right, tree=tree, physical_release=False,
                  archive_sha256=sha256(archive.read_bytes()).hexdigest(), files=expected)
    (destination / "review.json").write_bytes(json.dumps(record, sort_keys=True, indent=2).encode())
    print("review.json", sha256((destination / "review.json").read_bytes()).hexdigest())
    restore_app(destination)
    archive.rename(destination / "Mill-review.zip")
    print(tree, len(expected), "files", record["archive_sha256"])


def bundle(destination, output):
    """Wrap only the verified transfer files, with fixed metadata and no recompression."""
    names = ("Mill-review.zip", "restore.pyz", "review.json")
    with ZipFile(output, "x") as package:
        for name in names:
            package.writestr(ZipInfo(name), (destination / name).read_bytes())
    with ZipFile(output) as package:
        for name in names:
            if package.read(name) != (destination / name).read_bytes():
                raise ValueError(f"Transfer copy differs for {name}")
    print(output.name, sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main")
    parser.add_argument("gui")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--bundle", type=Path, help="Also create a new transfer ZIP for the three files")
    args = parser.parse_args()
    try:
        build(args.main, args.gui, args.destination)
        if args.bundle:
            bundle(args.destination, args.bundle)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
