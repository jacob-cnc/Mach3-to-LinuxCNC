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
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
GUI = "32b9dfd1150d6530580a7492d414baaf34c9517a"
MAIN = "b6d42ad9ee2a6f2a9a38a4cd9e021bb5c880c4a3"
CASES = ("test_46_retained_cam_snapshot_checks", "test_sim_window_recovery")


def stage(folder):
    folder.mkdir(mode=0o700)
    source = folder / "gui"
    cam = folder / "cam"
    cam.mkdir()
    files = {}
    for units in ("inch", "mm"):
        for code in (20, 21):
            name = f"plate-{units}-v2-G{code}.txt"
            data = subprocess.check_output(
                ["git", "show", f"{MAIN}:docs/cam/freecad/reconciled/{name}"], cwd=ROOT)
            (cam / name).write_bytes(data)
            files[name] = hashlib.sha256(data).hexdigest()
    raw = subprocess.check_output(["git", "archive", "--format=zip", GUI], cwd=ROOT)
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


def run(folder, python):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("MILL_", "PYTEST_"))}
    env.update(MILL_PYTHON=str(python), QT_QPA_PLATFORM="offscreen",
               PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(folder))
    for name, flag in zip(CASES, ({"MILL_SIM_CAM_DIR": str(folder / "cam")},
                                  {"MILL_SIM_WINDOW_RECOVERY": "1"})):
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
    parser.add_argument("--run-isolated-sim", type=Path, metavar="PYTHON")
    args = parser.parse_args()
    folder = args.destination.resolve()
    if args.run_isolated_sim:
        python = args.run_isolated_sim.absolute()
        if sys.platform != "linux" or os.geteuid() == 0 or not python.is_file():
            parser.error("Use an isolated Linux SIM host, normal user and existing test Python")
    stage(folder)
    if args.run_isolated_sim:
        run(folder, python)
