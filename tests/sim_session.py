"""Isolate LinuxCNC integration tests from persistent checkout state."""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess


def prepare_profile(source: Path, run: Path, seed: str = "") -> Path:
    """Copy only SIM inputs. Never import runtime state implicitly."""
    dest = run / "config" / "sim"
    dest.mkdir(parents=True)
    for name in ("display.sh", "industry-mill-sim.ini", "tool.tbl"):
        shutil.copy2(source / name, dest / name)
    for hal in source.glob("*.hal"):
        shutil.copy2(hal, dest / hal.name)
    subs = dest / "subroutines"
    subs.mkdir()
    for program in (source / "subroutines").glob("*.ngc"):
        shutil.copy2(program, subs / program.name)
    # LinuxCNC supports repeated keys. Reject ambiguous state paths.
    section = ""
    entries = {}
    for raw in (dest / "industry-mill-sim.ini").read_text(encoding="utf8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line.startswith("["):
            section = line.strip("[]").upper()
        elif "=" in line:
            key, value = line.split("=", 1)
            entries.setdefault((section, key.strip().upper()), []).append(value.strip())
    for section, option, expected in (("EMCIO", "TOOL_TABLE", "tool.tbl"),
                                      ("RS274NGC", "PARAMETER_FILE", "sim.var")):
        if entries.get((section, option)) != [expected]:
            raise ValueError(f"Unexpected SIM profile {option}")
    if seed:
        prior = Path(seed)
        if not prior.is_absolute() or prior.name != "sim.var" or not prior.is_file():
            raise ValueError("MILL_SIM_RESTART_VAR requires an absolute prior SIM sim.var path")
        if prior.stat().st_size == 0:
            raise ValueError("Empty restart parameter file")
        shutil.copyfile(prior, dest / "sim.var")
    return dest / "industry-mill-sim.ini"


def record_profile(ini: Path, stage: str):
    with (ini.parents[2] / "profile.log").open("a", encoding="utf8") as out:
        for name in (ini.name, "tool.tbl", "sim.var"):
            path = ini.parent / name
            digest = sha256(path.read_bytes()).hexdigest() if path.exists() else "absent"
            print(stage, name, digest, file=out)


@contextmanager
def headless(ini: Path):
    """Keep the profile and logs on exit, including on startup failure."""
    run = ini.parents[2]
    stop = run / "stop"
    env = dict(os.environ, MILL_HEADLESS="1", MILL_HEADLESS_STOP=str(stop))
    record_profile(ini, "startup")
    with (run / "linuxcnc.log").open("w") as log:
        proc = subprocess.Popen(["linuxcnc", str(ini)], cwd=str(ini.parent), env=env,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            yield proc
        finally:
            if proc.poll() is None:
                try:
                    stop.touch()
                    proc.wait(timeout=30)
                except (OSError, subprocess.TimeoutExpired):
                    proc.terminate()
                    proc.wait(timeout=10)
            record_profile(ini, "shutdown")
