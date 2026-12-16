"""Match the four offline plate samples to retained LinuxCNC SIM cycle records."""
import argparse
from itertools import zip_longest
from hashlib import sha256
from pathlib import Path
import re

CAM = Path(__file__).resolve().parents[1] / "docs/cam"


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
    parser.add_argument("--compare", nargs=2, metavar=("REFERENCE_NAME", "CANDIDATE"))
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
        for name, digest in checked_samples(folder).items():
            print(digest, name)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
