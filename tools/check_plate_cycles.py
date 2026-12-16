"""Match retained plate samples and feed edits to retained LinuxCNC SIM cycle records."""
import argparse
from itertools import zip_longest
from hashlib import sha256
from pathlib import Path
from math import isclose
import re

CAM = Path(__file__).resolve().parents[1] / "docs/cam"


def check_cycle(name, digest, log):
    log = re.sub(r"\x1b\[[0-9;]*m", "", log)
    jobs = re.findall(r"^Checked SIM job .*", log, re.M)
    if jobs != [f"Checked SIM job {name} {digest} Interpreter OK: 132 moves, "
                "all inside the soft limits; inside the accepted SIM subset"]:
        raise ValueError(f"SIM job mismatch for {name}")
    prompts = [f"SIM tool request {tool} spindle stopped" for tool in (1, 2, 1)]
    events = [line for line in log.splitlines() if line.startswith(
        ("Checked SIM job ", "SIM tool request ", "SIM endpoint "))]
    if (events[:-1] != jobs + prompts
            or not re.fullmatch(r"SIM endpoint " + re.escape(name)
                                + r" \([^)]+\) tools \[1, 2, 1\] manual idle", events[-1])
            or not re.search(r"^1 passed in ", log.split(events[-1], 1)[1], re.M)):
        raise ValueError(f"Missing completed SIM cycle for {name}")
    xyz = tuple(float(v) for v in events[-1].split("(")[1].split(")")[0].split(","))
    target = (3., 1.9375, -1 + 5 / 25.4)
    if len(xyz) != 3 or not all(isclose(v, t, rel_tol=0, abs_tol=0.00005)
                                for v, t in zip(xyz, target)):
        raise ValueError(f"Wrong final machine XYZ for {name}: {xyz}")


def checked_edits():
    from io import BytesIO
    import json
    from zipfile import ZipFile
    from replay_freecad_packet import DIGEST, PACKET

    packet = PACKET.read_bytes()
    if sha256(packet).hexdigest() != DIGEST:
        raise ValueError("Unexpected FreeCAD review archive")
    checked = {}
    with ZipFile(BytesIO(packet)) as archive:
        for model in ("inch", "mm"):
            for unit in ("G20", "G21"):
                case = f"{model}-{unit}"
                name = f"{case}-edit2.ngc"
                digest = sha256(archive.read(f"{case}/edit2.ngc")).hexdigest()
                replay = json.loads(archive.read(f"{case}/replay.json"))
                review = json.loads(archive.read(f"{case}/edit2.json"))
                if not digest == replay["program_sha256"] == review["files"]["reconciled"]["sha256"]:
                    raise ValueError(f"Review mismatch for {name}")
                log = (CAM / f"cycle-184-{case}.txt").read_text(encoding="utf8")
                check_cycle(name, digest, log)
                if (not re.search(r"^Recheck required press Check first: ", log, re.M)
                        or re.findall(r"^RESULT .*", log, re.M) != ["RESULT 0"]):
                    raise ValueError(f"Missing recheck or successful exit for {name}")
                checked[name] = digest
    return checked


def checked_samples(folder, records=CAM):
    entries = (folder / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    checked = {}
    for model in ("inch", "mm"):
        for unit in ("G20", "G21"):
            trial = 112 if (model == "inch") == (unit == "G20") else 132
            name = f"plate-{model}-v2-{unit}.txt"
            data = (folder / name).read_bytes()
            digest = sha256(data).hexdigest()
            if [line.split() for line in entries if line.split()[1:] == [name]] != [[digest, name]]:
                raise ValueError(f"Missing, duplicate or mismatched digest for {name}")
            log = (records / f"cycle-{trial}-{unit}.txt").read_text(encoding="utf8")
            check_cycle(name, digest, log)
            checked[name] = digest
    return checked


def commands(data):
    """Only ignore complete, single comments in this fixture's format."""
    return [(number, line) for number, line in
            enumerate(data.decode("utf8").splitlines(), 1)
            if line and not re.fullmatch(r"\([^()\r\n]*\)", line)]


def compare_post(folder, name, candidate):
    """Report the first changed block without transferring SIM evidence."""
    digest = checked_samples(folder)[name]
    reference = (folder / name).read_bytes()
    if sha256(reference).hexdigest() != digest:
        raise ValueError("Reference changed during review")
    data = candidate.read_bytes()
    actual = sha256(data).hexdigest()
    if actual == digest:
        return f"{name} exact SIM sample {actual}", 0
    missing = (None, "<end>")
    operation = "setup"
    stages = iter(("pocket", "drilling", "outside"))
    for expected, found in zip_longest(commands(reference), commands(data), fillvalue=missing):
        if expected[1].startswith("M6 "):
            operation = next(stages)
        if expected[1] != found[1]:
            return (f"{operation} mismatch at candidate line {found[0] or 'EOF'}: "
                    f"expected {expected[1]!r}, found {found[1]!r}. "
                    f"Review required for {actual}", 1)
    return f"Command lines match but file bytes differ. New SIM review required for {actual}", 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--feed-edits", action="store_true")
    options.add_argument("--compare", nargs=2, metavar=("REFERENCE_NAME", "CANDIDATE"))
    args = parser.parse_args()
    folder = CAM / "freecad/reconciled"
    try:
        if args.compare:
            name, path = args.compare
            if name not in checked_samples(folder):
                parser.error("Choose a retained v2 plate name")
            message, status = compare_post(folder, name, Path(path))
            print(message)
            raise SystemExit(status)
        for name, digest in (checked_edits() if args.feed_edits else checked_samples(folder)).items():
            print(digest, name)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
