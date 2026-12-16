"""Match the four offline plate samples to retained LinuxCNC SIM cycle records."""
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


if __name__ == "__main__":
    for name, digest in checked_samples(CAM / "freecad/reconciled").items():
        print(digest, name)
