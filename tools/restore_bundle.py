"""Restore one trusted Mill SIM transfer ZIP without extracting it by hand."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


def restore_bundle(bundle, destination, digest):
    # Parse exactly the bytes authenticated against the independent manifest.
    data = bundle.read_bytes()
    if sha256(data).hexdigest() != digest.lower():
        raise ValueError("Transfer SHA-256 mismatch. Check the published manifest.")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Choose a new folder. Already present: {destination}")
    with ZipFile(BytesIO(data)) as archive, TemporaryDirectory() as folder:
        names = ["Mill-review.zip", "restore.pyz", "review.json"]
        if sorted(archive.namelist()) != names:
            raise ValueError("Expected the three Mill SIM transfer files")
        root = Path(folder)
        for name in names:
            (root / name).write_bytes(archive.read(name))
        inventory = sha256((root / "review.json").read_bytes()).hexdigest()
        subprocess.run([sys.executable, "-I", "restore.pyz", "review.json",
                        "Mill-review.zip", str(destination.absolute()),
                        "--sha256", inventory], cwd=root, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("destination", type=Path, help="New source directory")
    parser.add_argument("--sha256", required=True, help="Trusted outer ZIP digest from the release manifest")
    args = parser.parse_args()
    try:
        restore_bundle(args.bundle, args.destination, args.sha256)
    except (BadZipFile, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print("SIM review sources restored. No controller was launched.")
