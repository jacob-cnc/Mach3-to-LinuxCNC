"""Stage pinned P4.7/P4.8 trials. Execution requires an isolated LinuxCNC SIM host."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo
from zipimport import zipimporter

ROOT = Path(__file__).resolve().parents[1]
GUI = "f5b1b9f3aa4760b6f2adf4f04eb36444469c5031"
MAIN = "679f8fde3e32bb35072debe023da09d804b62bb0"
ARC = "test_rs274_terminal_extreme"
CASES = ("test_46_retained_cam_snapshot_checks", "test_sim_window_recovery", ARC)


def payload(name):
    if isinstance(__loader__, zipimporter):
        with ZipFile(__loader__.archive) as archive:
            return archive.read(name)
    if name == "gui.zip":
        command = ["git", "-c", "core.autocrlf=false", "archive", "--format=zip", GUI]
    else:
        command = ["git", "show", f"{MAIN}:docs/cam/freecad/reconciled/{name}"]
    return subprocess.check_output(command, cwd=ROOT)


def pack(path):
    if isinstance(__loader__, zipimporter):
        raise ValueError("Build from the main checkout")
    with ZipFile(path, "x") as archive:
        archive.writestr(ZipInfo("__main__.py"), Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
        archive.writestr(ZipInfo("gui.zip"), payload("gui.zip"))
        for name in cam_names():
            archive.writestr(ZipInfo(name), payload(name))
    print(path, hashlib.sha256(path.read_bytes()).hexdigest())


def cam_names():
    return [f"plate-{units}-v2-G{code}.txt" for units in ("inch", "mm") for code in (20, 21)]


def stage(folder):
    folder.mkdir(mode=0o700)
    source = folder / "gui"
    cam = folder / "cam"
    cam.mkdir()
    files = {}
    for name in cam_names():
        data = payload(name)
        (cam / name).write_bytes(data)
        files[name] = hashlib.sha256(data).hexdigest()
    raw = payload("gui.zip")
    with ZipFile(io.BytesIO(raw)) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            path = source / item.filename
            if not path.resolve().is_relative_to(source.resolve()):
                raise ValueError("Archive path outside trial")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.read(item))
            if item.external_attr >> 16 & 0o111:
                path.chmod(0o700)
    test = (source / "tests/sim/test_sim_integration.py").read_text(encoding="utf8")
    if not all(name in test and digest in test for name, digest in files.items()):
        raise ValueError("CAM inputs differ from pinned integration fixture")
    manifest = dict(gui=GUI, main=MAIN, cam=files, cases=CASES)
    (folder / "inputs.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print("Staged only:", folder, flush=True)


def passed(report, name):
    root = ET.parse(report)
    cases = root.findall(".//testcase")
    return (len(cases) == 1 and cases[0].get("name") == name
            and not any(root.findall(".//" + tag) for tag in ("failure", "error", "skipped")))


def run(folder, python, *, interpreter_only=False):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("MILL_", "PYTEST_"))}
    env.update(MILL_PYTHON=str(python), QT_QPA_PLATFORM="offscreen",
               PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(folder))
    flags = {CASES[0]: {"MILL_SIM_CAM_DIR": str(folder / "cam")},
             CASES[1]: {"MILL_SIM_WINDOW_RECOVERY": "1"}, ARC: {}}
    for name in ((ARC,) if interpreter_only else (ARC, *CASES[:2])):
        flag = flags[name]
        report = folder / (name + ".xml")
        with (folder / (name + ".log")).open("xb") as log:
            result = subprocess.run(
                ["bash", "tools/run_sim_tests.sh", "-s", "-k", name, "--junitxml", str(report)],
                cwd=folder / "gui", env={**env, **flag}, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode or not report.is_file() or not passed(report, name):
            raise SystemExit(f"Incomplete {name}. Inspect logs in {folder}")
        print("SIM passed:", name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    actions = parser.add_mutually_exclusive_group()
    if not isinstance(__loader__, zipimporter):
        actions.add_argument("--pack", action="store_true",
                             help="Create a portable Python zipapp at destination instead of staging")
    actions.add_argument("--run-isolated-sim", type=Path, metavar="PYTHON")
    actions.add_argument("--interpreter-only", type=Path, metavar="PYTHON",
                         help="Run only the standalone rs274 test on the isolated SIM host")
    args = parser.parse_args()
    folder = args.destination.resolve()
    if getattr(args, "pack", False):
        pack(folder)
        raise SystemExit(0)
    runner = args.run_isolated_sim or args.interpreter_only
    if runner:
        python = runner.absolute()
        if sys.platform != "linux" or os.geteuid() == 0 or not python.is_file():
            parser.error("Use an isolated Linux SIM host, normal user and existing test Python")
    stage(folder)
    if runner:
        run(folder, python, interpreter_only=bool(args.interpreter_only))
