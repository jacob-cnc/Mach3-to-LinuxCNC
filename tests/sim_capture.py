"""Optional private replay evidence from the existing GUI-attached SIM test."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path


def capture_pair(halcmd, destination=""):
    """Return the two observations for lint. Save those same bytes on request."""
    folder = Path(destination) if destination else None
    if folder:
        if not folder.is_absolute():
            raise ValueError("MILL_SIM_HAL_CAPTURE must be an absolute new directory")
        folder.mkdir(mode=0o700)
    reports = {}
    metadata = {}
    for kind, filename in (("sig", "signals.txt"), ("pin", "pins.txt")):
        start = datetime.now(timezone.utc).isoformat()
        text = halcmd("-s", "show", kind)
        finish = datetime.now(timezone.utc).isoformat()
        if not text.strip():
            raise ValueError(f"empty HAL {kind} report")
        reports[kind] = text
        if folder:
            data = text.encode("utf8")
            with (folder / filename).open("xb") as stream:
                stream.write(data)
            metadata[filename] = dict(start=start, finish=finish, sha256=sha256(data).hexdigest())
    if folder:
        with (folder / "pair.json").open("x", encoding="utf8") as stream:
            json.dump(metadata, stream, indent=2)
    return reports["sig"], reports["pin"]
