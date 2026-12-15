"""P4.5: static checks on the SIM profile files (no LinuxCNC needed).

Catches a profile that could reach hardware or another profile's data, and the
LinuxCNC mistakes that otherwise only show up as an early exit at start-up:
a HAL module loaded twice, or a referenced file that does not exist.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "config" / "sim"
INI = SIM / "industry-mill-sim.ini"

# Hardware drivers that must never appear in a SIM profile.
HARDWARE = re.compile(r"\b(hm2_\w*|hostmot2|hal_parport|parport|hal_ppmc|"
                      r"pluto_\w*|mesa\w*|7i\d\d\w*)\b", re.I)


def _ini():
    # LinuxCNC repeats keys such as HALFILE; keep every value.
    multi = {}
    section = None
    for raw in INI.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("["):
            section = line.strip("[]")
            continue
        key, _, value = line.partition("=")
        multi.setdefault((section, key.strip()), []).append(value.strip())
    return multi


def _one(ini, section, key):
    values = ini.get((section, key), [])
    assert len(values) == 1, (section, key, values)
    return values[0]


def _inside_sim(rel):
    p = (SIM / rel).resolve()
    assert p.is_relative_to(SIM.resolve()), f"{rel} leaves config/sim"
    return p


def _hal_files(ini):
    return [_inside_sim(f) for f in ini[("HAL", "HALFILE")]]


def test_profile_marker_says_sim():
    assert _one(_ini(), "MILL_GUI", "PROFILE") == "sim"


def test_referenced_files_exist_inside_the_sim_profile():
    ini = _ini()
    assert _inside_sim(_one(ini, "EMCIO", "TOOL_TABLE")).is_file()
    # sim.var is ignored runtime state. Never require a prior SIM session.
    name = _one(ini, "RS274NGC", "PARAMETER_FILE")
    assert name == "sim.var"
    state = _inside_sim(name)
    assert not (SIM / name).is_symlink()
    assert not state.exists() or state.is_file()
    for sub in _one(ini, "RS274NGC", "SUBROUTINE_PATH").split(":"):
        assert _inside_sim(sub).is_dir(), sub
    files = _hal_files(ini)
    assert files and all(f.is_file() for f in files)
    for key in ("POSTGUI_HALFILE", "SHUTDOWN"):
        for f in ini.get(("HAL", key), []):
            assert _inside_sim(f).is_file(), f


def test_no_hardware_driver_in_the_sim_profile():
    for f in [INI, *SIM.glob("*.hal")]:
        for n, raw in enumerate(f.read_text().splitlines(), 1):
            code = raw.split("#", 1)[0]
            assert not HARDWARE.search(code), f"{f.name}:{n}: {raw.strip()}"


def test_each_hal_module_is_loaded_once():
    ini = _ini()
    seen = {}
    for f in _hal_files(ini):
        for n, raw in enumerate(f.read_text().splitlines(), 1):
            words = raw.split("#", 1)[0].split()
            if len(words) < 2 or words[0] != "loadrt":
                continue
            module = words[1]
            ref = re.fullmatch(r"\[(\w+)\](\w+)", module)
            if ref:
                module = _one(ini, *ref.groups())
            where = f"{f.name}:{n}"
            assert module not in seen, f"{module} loaded at {seen.get(module)} and {where}"
            seen[module] = where
    assert "logic" in seen and "motmod" in seen


def test_no_stray_backup_files_are_tracked():
    import subprocess  # noqa: PLC0415
    try:
        out = subprocess.run(["git", "ls-files", "config"], cwd=ROOT, text=True,
                             capture_output=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return              # not a git checkout (e.g. a source bundle)
    assert "config/sim/sim.var" not in out
    stray = [f for f in out if re.search(r"(\.bak|\.orig|~|\.swp)$", f)]
    assert not stray, stray
