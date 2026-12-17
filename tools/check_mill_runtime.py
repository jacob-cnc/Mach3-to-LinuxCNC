"""Read-only mill compatibility checks. Never start LinuxCNC or open a device."""
import argparse
import importlib
import importlib.metadata as md
from pathlib import Path
import platform
import site
import subprocess
import sys

# The Debian 13 mill target. See commissioning/pc/runtime-deps.md, which is the
# authority for these four values. LinuxCNC 2.9.10 declares
# python3 (>= 3.13~), python3 (<< 3.14), so the interpreter is not a preference.
# Debian supplies PyQt5 and the point release moves, so only its series is fixed;
# the exact version is printed below for the release record.
DEBIAN_VERSION_ID = "13"
PYTHON_SERIES = (3, 13)
LINUXCNC_VERSION = "2.9.10"
PYQT5_SERIES = "5.15."

root = Path(__file__).resolve().parents[1] / "runtime"
parser = argparse.ArgumentParser()
parser.add_argument("--files-only", action="store_true")
parser.add_argument("--test", action="store_true")
args = parser.parse_args()
errors = []

def check(ok, message):
    if not ok:
        errors.append(message)

def configured_linuxcnc(record):
    fields = record.split()
    if len(fields) != 3 or fields[:2] != ["installed", "ok"]:
        return False
    version = fields[2].split(":")[-1].split("-")[0].split("+")[0]
    return version == LINUXCNC_VERSION


def pins(name):
    pairs = {}
    for line in (root / name).read_text(encoding="utf-8-sig").splitlines():
        if "==" in line and not line.startswith("#"):
            key, version = line.split("==")
            check(key not in pairs, "duplicate " + key)
            pairs[key] = version
    return pairs

limits = pins("lathe-constraints.txt")
gui = pins("requirements-mill.txt")
dev = pins("requirements-test.txt")
check(len(limits) == 46, "unexpected lathe constraint count")
check(set(gui) == {"numpy", "pyqtgraph"} and set(dev) == {"pytest", "pytest-qt"}, "missing required pins")
# The mill-side pip pins stay equal to the lathe's so the lathe's own move to
# Debian 13 does not depend on the mill. PyQt5 is excluded: it comes from Debian
# and differs by release.
for name, version in {**gui, **dev}.items():
    check((limits | {"pytest-qt": "4.5.0"}).get(name) == version, name + " differs from lathe")
if not args.files_only:
    release = platform.freedesktop_os_release() if sys.platform == "linux" else {}
    check(sys.platform == "linux" and release.get("VERSION_ID") == DEBIAN_VERSION_ID
          and release.get("ID") == "debian",
          f"expected Debian {DEBIAN_VERSION_ID}, found "
          f"{release.get('ID', sys.platform)} {release.get('VERSION_ID', '?')}")
    check(sys.version_info[:2] == PYTHON_SERIES,
          "expected Python %d.%d.x, found %s" % (*PYTHON_SERIES, platform.python_version()))
    check(sys.prefix != sys.base_prefix and not site.ENABLE_USER_SITE, "isolate mill venv and disable user site")
    check(Path(site.getusersitepackages()) not in [Path(p) for p in sys.path], "user site on import path")
    for name in list(gui) + (["pytest", "pytest-qt"] if args.test else []):
        try:
            actual = md.version(name)
            check(actual == limits.get(name, actual), f"{name} {actual} differs from lathe")
            if name == "pytest-qt":
                check(actual == "4.5.0", "expected pytest-qt 4.5.0")
        except md.PackageNotFoundError:
            errors.append("missing " + name)
    for name in ("PyQt5.QtCore", "linuxcnc", "hal", "numpy", "pyqtgraph"):
        try:
            module = importlib.import_module(name)
            print(name, module.__file__)
            if name in ("PyQt5.QtCore", "linuxcnc", "hal"):
                check(str(module.__file__).startswith("/usr/lib/python3/dist-packages/"), name + " outside Debian bindings")
            else:
                # System site packages are visible by design, so a pinned module
                # can resolve to Debian's copy and still look right.
                check(Path(module.__file__).is_relative_to(Path(sys.prefix)),
                      name + " outside the mill environment")
            if name == "PyQt5.QtCore":
                check(module.PYQT_VERSION_STR.startswith(PYQT5_SERIES),
                      f"expected PyQt5 {PYQT5_SERIES}x, found {module.PYQT_VERSION_STR}")
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    try:
        fields = "-f=" + " ".join(chr(36) + "{" + key + "}" for key in
                                   ("db:Status-Status", "db:Status-Eflag", "Version"))
        result = subprocess.run(["dpkg-query", "-W", fields, "linuxcnc-uspace"],
                                capture_output=True, text=True)
        check(result.returncode == 0 and configured_linuxcnc(result.stdout),
              f"expected configured LinuxCNC {LINUXCNC_VERSION} package, found {result.stdout.strip()!r}")
    except OSError:
        errors.append("dpkg-query unavailable")
    # The exact versions the checklist asks to be recorded. Printed whether or
    # not the checks passed, so a failing report still carries the evidence.
    print("record: python", platform.python_version(), "on", release.get("PRETTY_NAME", "unknown"))
    try:
        from PyQt5 import QtCore
        print("record: PyQt5", QtCore.PYQT_VERSION_STR, "Qt", QtCore.qVersion())
    except Exception as exc:
        print("record: PyQt5 unavailable:", exc)
if errors:
    sys.exit("\n".join(errors))
print("Repository pins agree" if args.files_only else "Runtime checks passed")
