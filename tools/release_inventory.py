"""Build a two-commit engineering inventory and compare optional restored ZIPs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
MESA = "reference/mesa/"
MESA_LIST = MESA + "SHA256SUMS"
MESA_REQUIRED = {"7i95t/7i95t_" + variant + ext
                 for variant in ("1pwmd", "d") for ext in (".bin", ".pin")} | {
    "manuals/7i73man.pdf", "manuals/7i95tman.pdf", "manuals/spinx1aman.pdf"}
GUI_SCRIPTS = ("launch_gui.sh", "config/sim/display.sh", "run_tests.sh",
               "tools/run_sim_tests.sh", "tools/setup_mill_venv.sh")
REQUIRED = {
    "main": ("PROJECT_PLAN.md", "STATUS.md", "docs/hardware/io-register.md",
             "docs/hardware/schematics/qet/3040.qet", "docs/hardware/schematics/legend.md",
             "docs/hardware/schematics/paths.csv", "docs/hardware/firmware.md",
             "reference/mesa/SHA256SUMS", "docs/hardware/survey.md",
             "agent-sync/HANDOFF.md", "runtime/requirements-mill.txt"),
    "gui": ("gui/app.py", "machine/interface.py", "launch_gui.sh",
            "config/sim/industry-mill-sim.ini", "config/sim/industry-mill-sim.hal",
            "config/sim/tool.tbl", "tests/sim/test_sim_integration.py",
            "agent-sync/claude-gui.md"),
}


def check_mesa(data, files):
    """Check reference artifacts against the list from the same main commit."""
    listed = set()
    for line in data.decode("ascii").splitlines():
        digest, sep, name = line.partition("  ")
        if not sep or not name or name == "SHA256SUMS" or name in listed:
            raise ValueError(f"Invalid or duplicate Mesa entry {line!r}")
        entry = files.get(MESA + name)
        if not entry or not entry["size"] or entry["sha256"] != digest:
            raise ValueError(f"Missing, empty or mismatched Mesa reference {name}")
        listed.add(name)
    expected = MESA_REQUIRED | {path[len(MESA):] for path in files
                                if path.startswith(MESA) and path != MESA_LIST}
    if expected - listed:
        raise ValueError(f"Missing Mesa checksums {sorted(expected - listed)}")


def check_script(name, mode, data):
    if (mode != "100755" or not data.startswith(b"#!/usr/bin/env bash\n")
            or b"\r" in data or b"\0" in data):
        raise ValueError(f"Review script mode, interpreter and line endings for {name}")


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def inventory(role, revision):
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    rows = git("ls-tree", "-rz", commit).split(b"\0")
    files = {}
    mesa_list = b""
    with subprocess.Popen(["git", "--no-replace-objects", "cat-file", "--batch"],
                          cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for row in rows:
            if not row:
                continue
            header, name = row.decode().split("\t", 1)
            mode, kind, oid = header.split()
            if kind != "blob" or mode not in ("100644", "100755"):
                raise ValueError(f"Review special entry {name}")
            proc.stdin.write((oid + "\n").encode())
            proc.stdin.flush()
            got, typ, length = proc.stdout.readline().decode().split()
            data = proc.stdout.read(int(length))
            if (got != oid or typ != kind or len(data) != int(length)
                    or proc.stdout.read(1) != b"\n"):
                raise ValueError(f"Invalid Git response for {name}")
            if role == "gui" and name in GUI_SCRIPTS:
                check_script(name, mode, data)
            if role == "main" and name == MESA_LIST:
                mesa_list = data
            files[name] = dict(mode=mode, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        proc.stdin.close()
        if proc.wait():
            raise ValueError("Git object read failed")
    missing = set(REQUIRED[role]) - files.keys()
    if role == "gui":
        missing.update(set(GUI_SCRIPTS) - files.keys())
    if missing:
        raise ValueError(f"{role} missing {sorted(missing)}")
    if role == "main":
        check_mesa(mesa_list, files)
    return dict(commit=commit, files=files)


def verify_zip(path, files):
    seen = set()
    with ZipFile(path) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            name = item.filename
            if name in seen or name not in files:
                raise ValueError(f"Duplicate or unexpected file {name}")
            expected = files[name]
            if item.file_size != expected["size"]:
                raise ValueError(f"Size mismatch {name}")
            if hashlib.sha256(archive.read(item)).hexdigest() != expected["sha256"]:
                raise ValueError(f"Digest mismatch {name}")
            seen.add(name)
    if files.keys() - seen:
        raise ValueError(f"Missing files {sorted(files.keys() - seen)[:5]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main")
    parser.add_argument("gui")
    parser.add_argument("--archives", nargs=2, type=Path, metavar=("MAIN_ZIP", "GUI_ZIP"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = dict(schema=1, status="engineering review only", physical_release=False,
                      installed_firmware=None, approved_parameters=None, owner_signoff=None,
                      archive_bytes_verified=False)
        for role in REQUIRED:
            report[role] = inventory(role, getattr(args, role))
        if args.archives:
            for role, path in zip(REQUIRED, args.archives):
                verify_zip(path, report[role]["files"])
            report["archive_bytes_verified"] = True
        with args.output.open("x", encoding="utf8", newline="\n") as out:
            json.dump(report, out, sort_keys=True, indent=2)
            out.write("\n")
        for role in REQUIRED:
            print(role, report[role]["commit"], len(report[role]["files"]), "files")
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
