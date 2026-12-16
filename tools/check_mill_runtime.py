"""Read-only mill compatibility checks. Never start LinuxCNC or open a device."""
import argparse
import importlib
import importlib.metadata as md
from pathlib import Path
import platform
import site
import subprocess
import sys

root = Path(__file__).resolve().parents[1] / "runtime"
parser = argparse.ArgumentParser()
parser.add_argument("--files-only", action="store_true")
parser.add_argument("--test", action="store_true")
args = parser.parse_args()
errors = []

def check(ok, message):
    if not ok:
        errors.append(message)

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
for name, version in {**gui, **dev}.items():
    check((limits | {"pytest-qt": "4.5.0"}).get(name) == version, name + " differs from lathe")
if not args.files_only:
    check(sys.platform == "linux" and platform.freedesktop_os_release().get("VERSION_ID") == "12"
          and platform.freedesktop_os_release().get("ID") == "debian", "expected Debian 12")
    check(platform.python_version() == "3.11.2", "expected Python 3.11.2")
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
            if name == "PyQt5.QtCore":
                check(module.PYQT_VERSION_STR == limits["PyQt5"], "PyQt5 mismatch")
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    try:
        result = subprocess.run(["dpkg-query", "-W", "-f=" + chr(36) + "{Version}", "linuxcnc-uspace"], capture_output=True, text=True)
        version = result.stdout.split(":")[-1].split("-")[0].split("+")[0]
        check(result.returncode == 0 and version == "2.9.6", "verify LinuxCNC 2.9.6 package")
    except OSError:
        errors.append("dpkg-query unavailable")
if errors:
    sys.exit("\n".join(errors))
print("Repository pins agree" if args.files_only else "Runtime checks passed")
