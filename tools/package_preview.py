"""Finish a fresh PyInstaller preview after the two offline capture runs."""
import argparse
import json
import re
from pathlib import Path
import zipfile

from PyQt5.QtGui import QImage
from replay_gui import ROOT, replay
from verify_preview import inventory, verify, digest

LAUNCH = ('@echo off\r\ncd /d "%~dp0Industry Mill 3040" || exit /b 1\r\n'
          'start "" ".\\Industry Mill 3040.exe" --mode offline\r\n')
NOTES = """
Try the CAM plate in a fresh OFFLINE MOCK session. No power or Start is needed.
In Edit choose Open, select All files and browse to the Samples folder.
Open plate-mm-v2-G21.txt and press Preview. Compare plate-mm-v2-G20.txt.
The model stays metric while the posted coordinates change from mm to inches.
Compare plate-inch-v2-G20.txt for the inch model with the same output units.
Expect the same plate outline with small rounding differences. The rough plot
assumes work zero. It cannot confirm the approach or fixture clearance.
To check file identity in OFFLINE MOCK, use Load to controller, then Run >
Copy SHA-256. Compare all 64 characters with Samples/SHA256SUMS.
Use these examples only for offline review. Keep edits in a separate folder.

Press F12 to toggle control names. Use the shots folder to compare views.
Run > Copy SHA-256 identifies the staged bytes. A resume has a separate hash.
Diagnostics > Save log keeps history in your home folder. Keep it private.
Diagnostics > Select a signal to see drawing paths and shared returns.
Open Wiring/finder.html in a browser to search the same proposed routes.
Try x-pos-cmd for the X drive and x-pos-fb for its four encoder conductors.
The Wiring folder also contains the review PDF and the conductor worksheet.
HOLD means the path is unresolved. All traces are unverified design references.
The offline mock has no physical scale data. Do not use it to assess calibration.

Optional check before use with Python 3.11 in this folder
python -B verify_preview.py .
"""


def include_samples(folder, destination):
    hashes = dict(line.split()[::-1] for line in
                  (folder / "SHA256SUMS").read_text(encoding="ascii").splitlines())
    names = [f"plate-{model}-v2-G{unit}.txt"
             for model in ("inch", "mm") for unit in (20, 21)]
    for name in names:
        if digest(folder / name) != hashes.get(name):
            raise ValueError(f"Unexpected CAM sample bytes in {name}")
    destination.mkdir()
    for name in names:
        (destination / name).write_bytes((folder / name).read_bytes())
    (destination / "SHA256SUMS").write_bytes(
        "".join(f"{hashes[name]}  {name}\n" for name in names).encode("ascii"))


def package(source, bundle, restore):
    queue = (ROOT / "agent-sync/gui-review.txt").read_text(encoding="ascii")
    tree = replay(ROOT, queue, source)
    archive = bundle.with_name(bundle.name + ".zip")
    if archive.exists() or restore.exists():
        raise ValueError("Choose new ZIP and restore destinations")
    if {p.name for p in bundle.iterdir()} != {"Industry Mill 3040", "demo.png", "shots"}:
        raise ValueError("Expected a fresh build and both offline captures")
    exe = bundle / "Industry Mill 3040/Industry Mill 3040.exe"
    drawing = Path("docs/hardware/schematics/diagnostic-wiring.json")
    packaged = exe.parent / "_internal" / drawing
    if not packaged.is_file() or digest(packaged) != digest(ROOT / drawing):
        raise ValueError("Missing or stale Diagnostics wiring data in the frozen application")
    if not exe.is_file() or QImage(str(bundle / "demo.png")).isNull():
        raise ValueError("Missing executable or demo")
    shots = bundle / "shots"
    names = (shots / "names.txt").read_text(encoding="utf8")
    if "OFFLINE MOCK" not in names or "Copy SHA-256" not in names:
        raise ValueError("Missing offline banner or Run revision control")
    expected = {"names.txt"}
    for n, tab in enumerate("manual run edit tools offsets probing diagnostics help".split(), 1):
        stem = f"{n:02d}-{tab}"
        pair = [stem + suffix for suffix in (".png", "-plain.png")]
        expected.update(pair)
        a, b = (QImage(str(shots / name)) for name in pair)
        if a.size() != b.size() or a == b or (a.width(), a.height()) != (1920, 1080):
            raise ValueError(f"Invalid inspection pair for {tab}")
    if {p.name for p in shots.iterdir()} != expected:
        raise ValueError("Unexpected inspection files")
    revision = json.loads(packaged.read_text(encoding="utf8"))["revision"]
    if not re.fullmatch(r"[A-Z]+", revision):
        raise ValueError("Unexpected drawing revision")
    folder = (ROOT / drawing).parent
    pdf = folder / "qet" / f"3040-Review-{revision}.pdf"
    references = (folder / "finder.html", folder / "conductors.csv", pdf)
    if not all(path.is_file() for path in references):
        raise ValueError("Missing drawing references")
    include_samples(ROOT / "docs/cam/freecad/reconciled", bundle / "Samples")
    restore.mkdir()
    (bundle / "Wiring").mkdir()
    for ref in references:
        (bundle / "Wiring" / ref.name).write_bytes(ref.read_bytes())
    guide = (ROOT / "docs/offline-setup.md").read_text(encoding="utf8")
    (bundle / "Start here.txt").write_text(guide + NOTES + f"\nReview tree {tree}\n", encoding="utf8")
    (bundle / "Open Offline.cmd").write_bytes(LAUNCH.encode("ascii"))
    (bundle / "gui-review.txt").write_bytes(queue.encode("ascii"))
    (bundle / "verify_preview.py").write_bytes((ROOT / "tools/verify_preview.py").read_bytes())
    (bundle / "SHA256SUMS").write_bytes(inventory(bundle).encode())
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        for path in bundle.rglob("*"):
            if path.is_file():
                z.write(path, path.relative_to(bundle.parent))
    with zipfile.ZipFile(archive) as z:
        z.extractall(restore)
    verify(restore / bundle.name)
    print(archive, archive.stat().st_size, digest(archive))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "bundle", "restore"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    package(args.source.resolve(), args.bundle.resolve(), args.restore.resolve())
