"""Replay the retained jobs through the GUI's standalone CAM checker."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

PACKET = Path(__file__).resolve().parents[1] / "docs/cam/FreeCAD-Mock-Review.zip"
DIGEST = "34ddc5fc499c3c55b9de188a6309500ed24eedfa1106fd5fe7ed5bf400fa5060"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gui", type=Path, help="Trusted GUI checkout")
    parser.add_argument("--subset-only", action="store_true")
    args = parser.parse_args()
    data = PACKET.read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        parser.error("Unexpected packet revision")
    sys.path.insert(0, str(args.gui.resolve(strict=True) / "tools"))
    import check_cam_outputs as checker

    # Match check_cam_editor.play_revision in this process only.
    checker.TOOLS = "T1 P1 D0.125 Z+1.0 ;mock T1\nT2 P2 D0.25 Z+0.75 ;mock T2\n"
    checker.G54 = (3., 3., -2.)
    checker.POSE = (0., 0., 0.)
    with TemporaryDirectory(prefix="freecad-review-") as tmp, ZipFile(BytesIO(data)) as archive:
        paths = []
        for source in ("inch", "mm"):
            for unit in ("G20", "G21"):
                case = f"{source}-{unit}"
                program = archive.read(f"{case}/edit2.ngc")
                replay = json.loads(archive.read(f"{case}/replay.json"))
                review = json.loads(archive.read(f"{case}/edit2.json"))
                digest = sha256(program).hexdigest()
                if not digest == replay["program_sha256"] == review["files"]["reconciled"]["sha256"]:
                    parser.error(f"{case} revision mismatch")
                path = Path(tmp) / f"{case}-edit2.ngc"
                path.write_bytes(program)
                paths.append(str(path))
        if args.subset_only:
            results = [checker.scan(Path(p).read_text(encoding="utf8"), {1, 2}, spindle_tool=0)
                       for p in paths]
            for path, result in zip(paths, results):
                print(Path(path).name, result.summary())
            print("Subset only. Interpreter and travel unchecked.")
            return int(any(not r.ok for r in results))
        return checker.main(paths)


if __name__ == "__main__":
    sys.exit(main())
