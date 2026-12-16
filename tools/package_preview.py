"""Finish a fresh PyInstaller preview after the two offline capture runs."""
import argparse
import csv
import xml.etree.ElementTree as ET
import subprocess
import sys
import tempfile
import json
import re
from pathlib import Path
import zipfile

from PyQt5.QtGui import QImage
from check_plate_cycles import checked_samples
from replay_gui import ROOT, replay
from verify_preview import inventory, verify, digest

LAUNCH = ('@echo off\r\ncd /d "%~dp0Industry Mill 3040" || exit /b 1\r\n'
          'start "" ".\\Industry Mill 3040.exe" --mode offline\r\n')
NOTES = """
Open Review.txt for the GUI proposals, drawing references and review limits.
Try the CAM plate in a fresh OFFLINE MOCK session. No power or Start is needed.
In Edit choose Open. If needed, select All files and browse to Samples.
Open plate-mm-v2-G21.txt and press Preview. Compare plate-mm-v2-G20.txt.
The model stays metric while the posted coordinates change from mm to inches.
Compare plate-inch-v2-G20.txt for the inch model with the same output units.
Expect the same plate outline with small rounding differences. The rough plot
assumes work zero. It cannot confirm the approach or fixture clearance.
To check file identity in OFFLINE MOCK, use Load to controller, then Run >
Copy SHA-256. Compare all 64 characters with Samples/SHA256SUMS.
Use these examples only for offline review. Keep edits in a separate folder.

Press F12 for control codes and Shift+F12 for their names on the current tab.
Use the shots folder to compare views.
Run > Copy SHA-256 identifies the staged bytes. A resume has a separate hash.
Diagnostics > Save log keeps history in your home folder. Keep it private.
Diagnostics > Select a signal to see drawing paths and shared returns.
Double-click a signal to open its paths in the local browser.
Alternatively open Wiring/finder.html and choose a Diagnostics ID.
Filter Wiring/legend.csv by Device or Diagnostics IDs for terminal details.
Try x-pos-cmd for the X drive and x-pos-fb for its four encoder conductors.
For a scale trace, search LSX and compare the DE9 and TB1 terminals with
the Closed-loop axis trace in the legend. Use Drive enable trace to follow
the separate SSR assignments. In the finder, select a HOLD topic to print
only those paths. A HOLD row is an unresolved or reserved drawing path.
Open Wiring/3040-Overhead.html and choose a Diagnostics ID or individual wire.
For M01, compare the X step lead and four feedback leads.
The adjacent PDF has print tiles and the SVG is editable. Orange dashes mean HOLD.
Open Wiring/3040-Panel.html to trace a path across sheets, or print the PDF.
Edit a copy of Wiring/3040-Panel.drawio in diagrams.net.
The Wiring folder also contains the review PDF and the conductor worksheet.
Open Wiring/docs/hardware/schematics/legend.md for the device and terminal index.
The editable QElectroTech master is beside the legend in qet/3040.qet.
Keep the original copy unchanged. All drawings are for review only.
The bundled HAL fragment is an incomplete design reference. Never load it.
HOLD means the path is unresolved. All traces are unverified design references.
Diagnostics > Open synthetic XYZ scale recording opens a local browser view.
Compare XY, XZ, YZ and Isometric below the waveform at tick 450.
The offline mock has no physical scale data. Do not use it to assess calibration.

Optional check before use with Python 3.11 in this folder
python -B verify_preview.py .
"""


def include_samples(folder, destination):
    hashes = checked_samples(folder)
    names = list(hashes)
    destination.mkdir()
    for name in names:
        (destination / name).write_bytes((folder / name).read_bytes())
        if digest(destination / name) != hashes[name]:
            raise ValueError(f"CAM sample changed during packaging: {name}")
    (destination / "SHA256SUMS").write_bytes(
        "".join(f"{hashes[name]}  {name}\n" for name in names).encode("ascii"))


def overhead_files(folder):
    """Require one route per E07 wire and numbered ribbon position."""
    def rows(name):
        with (folder / name).open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    expected = {row["Drawing ID"]: row["Path"] for row in rows("wire-ends.csv")}
    for row in rows("ribbons.csv"):
        wire = row["cable"] + "." + row["socket"].split(".")[1]
        expected[wire] = wire if row["state"] == "Unused" else row["path"]
    files = tuple(folder / "overhead" / ("3040-Overhead." + ext)
                  for ext in ("svg", "html", "pdf"))
    svg = files[0].read_text(encoding="utf8")
    groups = ET.fromstring(svg).findall("{*}g[@data-path]")
    mapped = {g.attrib["id"].removeprefix("wire-"): g.attrib["data-path"] for g in groups}
    if len(groups) != len(mapped) or any(mapped.get(k) != v for k, v in expected.items()):
        raise ValueError("Overhead route IDs differ from wire ends or ribbon schedule")
    from overhead_view import viewer
    if viewer(svg) != files[1].read_text(encoding="utf8"):
        raise ValueError("Interactive overhead drawing or Diagnostics index is stale")
    return files


def review_record(bundle, queue, tree, revision, exe):
    """Identify both inputs without treating a proposal as an adopted revision."""
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    repo = "https://github.com/jacob-cnc/Mach3-to-LinuxCNC"
    base = queue.splitlines()[0].split()[1]
    patches = [line.split()[1] for line in queue.splitlines() if line.startswith("patch ")]
    lines = [
        f"{bundle.name}  |  Windows offline review only",
        "No physical release. Installed firmware and approved parameters remain unverified.",
        "Both pumps are manual. Never use this preview to commission the machine.",
        "",
        f"GUI base  {repo}/commit/{base}",
        f"Reviewed GUI tree  {tree}",
        "Additional review commits in application order (see gui-review.txt)",
        *([f"  {repo}/commit/{oid}" for oid in patches] or ["  None"]),
        "",
        f"Engineering checkout HEAD  {commit}",
        f"Drawing review {revision}  |  Wiring/legend.csv and Wiring/3040-Overhead.html",
        f"I/O register  {repo}/blob/{commit}/docs/hardware/io-register.md",
        f"Firmware evidence  {repo}/blob/{commit}/docs/hardware/firmware.md",
        "",
        "Offline demo and eight inspection image pairs are in demo.png and shots/.",
        "SHA256SUMS covers the bundled files. Verify the ZIP against the separately",
        "published digest before running the extracted verification helper.",
        f"Executable SHA-256  {digest(exe)}",
        f"Packaging script SHA-256  {digest(Path(__file__))}",
    ]
    (bundle / "Review.txt").write_text("\n".join(lines) + "\n", encoding="utf8")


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
    with tempfile.TemporaryDirectory() as tmp:
        expected_view = Path(tmp) / "scale-replay.html"
        subprocess.run([sys.executable, str(ROOT / "tools/build_loop_view.py"),
                        str(expected_view)], check=True)
        if digest(packaged.with_name(expected_view.name)) != digest(expected_view):
            raise ValueError("Stale synthetic recording")
    if not exe.is_file() or QImage(str(bundle / "demo.png")).isNull():
        raise ValueError("Missing executable or demo")
    shots = bundle / "shots"
    names = (shots / "names.txt").read_text(encoding="utf8")
    if not all(label in names for label in (
            "OFFLINE MOCK", "Copy SHA-256", "Open synthetic XYZ scale recording")):
        raise ValueError("Missing offline banner, Run revision control or synthetic recording")
    codes = Path("gui/inspect_codes.json")
    if digest(exe.parent / "_internal" / codes) != digest(source / codes):
        raise ValueError("Inspection code registry differs from the preview source")
    if re.search(r"^[A-Z][0-9]+[*]\t", names, re.M) or "D20\tdiag.replay\t" not in names:
        raise ValueError("Register all inspection codes including the scale recording")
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
    references = (folder / "finder.html", folder / "conductors.csv", folder / "legend.csv", pdf)
    references += tuple(folder / "atlas" / ("3040-Panel." + ext)
                        for ext in ("html", "pdf", "drawio"))
    references += overhead_files(folder)
    finder = packaged.with_name("finder.html")
    if not finder.is_file() or digest(finder) != digest(folder / "finder.html"):
        raise ValueError("Missing or stale wiring finder in the frozen application")
    if not all(path.is_file() for path in references):
        raise ValueError("Missing drawing references")
    subprocess.run([sys.executable, "-B", str(folder / "qet/check.py")], check=True)
    subprocess.run([sys.executable, "-B", str(folder / "legend.py"), "--hal",
                    str(source / "config/live/hm2-7i95t.hal")], check=True)
    # Keep the master legend byte-identical and preserve its relative links.
    index = folder / "legend.md"
    links = re.findall(r"\]\(([^#)]+)", index.read_text(encoding="utf8"))
    local = {index, folder / "paths.csv"}
    for link in links:
        if link.startswith("https://"):
            continue
        target = (folder / link).resolve(strict=True)
        if not target.is_relative_to(ROOT) or target.suffix not in {
                ".md", ".csv", ".qet", ".in"}:
            raise ValueError(f"Unexpected legend reference: {link}")
        local.add(target)
    if folder / "qet/3040.qet" not in local:
        raise ValueError("Legend must reference the editable QET master")
    include_samples(ROOT / "docs/cam/freecad/reconciled", bundle / "Samples")
    restore.mkdir()
    (bundle / "Wiring").mkdir()
    for ref in local:
        target = bundle / "Wiring" / ref.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(ref.read_bytes())
    for ref in references:
        (bundle / "Wiring" / ref.name).write_bytes(ref.read_bytes())
    guide = (ROOT / "docs/offline-setup.md").read_text(encoding="utf8")
    (bundle / "Start here.txt").write_text(guide + NOTES + f"\nReview tree {tree}\n", encoding="utf8")
    (bundle / "Open Offline.cmd").write_bytes(LAUNCH.encode("ascii"))
    (bundle / "gui-review.txt").write_bytes(queue.encode("ascii"))
    review_record(bundle, queue, tree, revision, exe)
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
