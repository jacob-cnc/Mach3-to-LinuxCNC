"""Package a trusted pair of Git archives for a subsequent Git-free source restore."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from release_inventory import git, inventory, verify_zip


def package(folder, output):
    raw = (folder / "inventory.json").read_bytes()
    report = json.loads(raw)
    if (report["schema"] != 1 or report["archive_bytes_verified"] is not True
            or report["physical_release"] is not False or report["approved_parameters"] is not None):
        raise ValueError("Expected verified engineering review inventory")
    contents = {"inventory.json": raw}
    for role in ("main", "gui"):
        if inventory(role, report[role]["commit"]) != report[role]:
            raise ValueError(f"Inventory differs from Git for {role}")
        path = folder / (role + ".zip")
        contents[path.name] = path.read_bytes()
    for role in ("main", "gui"):
        verify_zip(BytesIO(contents[role + ".zip"]), report[role]["files"])
    with ZipFile(BytesIO(contents["main.zip"])) as archive:
        for name in ("restore_sources.py", "check_restore.py", "release_inventory.py"):
            contents[name] = archive.read("tools/" + name)
        queue = archive.read("agent-sync/gui-review.txt").decode().splitlines()
    tree = git("rev-parse", report["gui"]["commit"] + "^{tree}").decode().strip()
    if queue[-1] != "tree " + tree:
        raise ValueError("GUI tree differs from the final main review checkpoint")
    digest = sha256(raw).hexdigest()
    args = f"-E -s -B restore_sources.py --sha256 {digest} inventory.json main.zip gui.zip restored"
    contents["Restore.cmd"] = (
        '@echo off\r\nsetlocal\r\ncd /d "%~dp0" || exit /b 1\r\n'
        f'py -3.11 {args}\r\n'
        'if errorlevel 1 (echo Restore failed. Use a fresh directory. & pause & exit /b 1)\r\n'
        'echo Verified. Open restored\\main\\README.md first.\r\npause\r\n'
    ).encode("ascii")
    contents["README.txt"] = f"""Industry Mill 3040 | Engineering source review only

Main  {report['main']['commit']}
GUI   {report['gui']['commit']}

After verifying the outer archive against the published hash, extract it to a
short new path. Keep both inner ZIPs intact. Run Restore.cmd with the Windows
Python 3.11 launcher, or run the following on Linux with Python 3.11

python3 {args}

Restore needs no Git or network. Use a fresh extraction after a failed attempt.
Use restored/main for the current drawings, wiring legend and limitations.
Use restored/gui for the reviewed software. Its hardware documents are older.
See restored/main/docs/gui-integration.md for the review queue and setup.
No dependencies, private backups or approved parameters are included.
Do not launch LIVE. Verify the controller separately before commissioning.
""".encode("ascii")
    with ZipFile(output, "x") as archive:
        for name, data in contents.items():
            archive.writestr(ZipInfo(name), data)
    print("Inventory SHA-256", digest)
    print("Package SHA-256", sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="inventory.json, main.zip and gui.zip")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package(args.folder, args.output)
