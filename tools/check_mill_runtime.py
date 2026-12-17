"""Read-only mill compatibility checks. Never start LinuxCNC or open a device.

Target (Jacob, 2026-12-17): Debian 13 "trixie", /usr/bin/python3 3.13,
LinuxCNC 2.9.10, Debian PyQt5 5.15.11. The mill moved off the lathe's
Debian 12 / Python 3.11 / PyQt5 5.15.9 lock: PyQt5 5.15.9 segfaults on import
under Python 3.13. The lathe follows later from a disk image.
"""
import argparse
import importlib
import importlib.metadata as md
from pathlib import Path
import platform
import site
import subprocess
import sys

DEBIAN = "13"
PYTHON = (3, 13)
LINUXCNC = "2.9.10"
# Debian supplies PyQt5 and its point release can move, so only the series is
# required there (main's checker, 8545a25, does the same); the exact version is
# printed as a record line. pip supplies the rest inside the isolated mill venv.
PYQT5_SERIES = "5.15."
PINS = {"PyQt5": "5.15.11", "numpy": "2.4.5", "pyqtgraph": "0.14.0"}
TEST_PINS = {"pytest": "9.2.0", "pytest-qt": "4.5.0"}

ROOT = Path(__file__).resolve().parents[1] / "runtime"


def configured_linuxcnc(record):
    fields = record.split()
    if len(fields) != 3 or fields[:2] != ["installed", "ok"]:
        return False
    version = fields[2].split(":")[-1].split("-")[0].split("+")[0]
    return version == LINUXCNC


def pins(name, check):
    pairs = {}
    for line in (ROOT / name).read_text(encoding="utf-8-sig").splitlines():
        if "==" in line and not line.startswith("#"):
            key, version = (s.strip() for s in line.split("=="))
            check(key not in pairs, "duplicate " + key)
            pairs[key] = version
    return pairs


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--files-only", action="store_true")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args(argv)
    errors = []

    def check(ok, message):
        if not ok:
            errors.append(message)

    gui = pins("requirements-mill.txt", check)
    dev = pins("requirements-test.txt", check)
    check(set(gui) == {"numpy", "pyqtgraph"} and set(dev) == {"pytest", "pytest-qt"},
          "missing required pins")
    for name, version in {**gui, **dev}.items():
        check({**PINS, **TEST_PINS}.get(name) == version, f"{name} {version} differs from the mill target")
    if not args.files_only:
        osr = platform.freedesktop_os_release() if sys.platform == "linux" else {}
        check(osr.get("ID") == "debian" and osr.get("VERSION_ID") == DEBIAN,
              f"expected Debian {DEBIAN}, found "
              f"{osr.get('ID', sys.platform)} {osr.get('VERSION_ID', '?')}")
        check(sys.version_info[:2] == PYTHON,
              "expected Python %d.%d.x, found %s" % (*PYTHON, platform.python_version()))
        check(sys.prefix != sys.base_prefix and not site.ENABLE_USER_SITE,
              "isolate mill venv and disable user site")
        check(Path(site.getusersitepackages()) not in [Path(p) for p in sys.path],
              "user site on import path")
        wanted = {k: v for k, v in PINS.items() if k != "PyQt5"}
        if args.test:
            wanted.update(TEST_PINS)
        for name, version in wanted.items():
            try:
                actual = md.version(name)
                check(actual == version, f"{name} {actual} differs from the mill target {version}")
            except md.PackageNotFoundError:
                errors.append("missing " + name)
        for name in ("PyQt5.QtCore", "linuxcnc", "hal", "numpy", "pyqtgraph"):
            try:
                module = importlib.import_module(name)
                print(name, module.__file__)
                if name in ("PyQt5.QtCore", "linuxcnc", "hal"):
                    check(str(module.__file__).startswith("/usr/lib/python3/dist-packages/"),
                          name + " outside Debian bindings")
                else:
                    # System site packages are visible by design, so a pinned
                    # module could resolve to Debian's copy and still look right.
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
                  f"expected configured LinuxCNC {LINUXCNC} package, found {result.stdout.strip()!r}")
        except OSError:
            errors.append("dpkg-query unavailable")
        # Versions the install checklist records, printed even when checks fail.
        print("record: python", platform.python_version(), "on", osr.get("PRETTY_NAME", "unknown"))
        try:
            from PyQt5 import QtCore
            print("record: PyQt5", QtCore.PYQT_VERSION_STR, "Qt", QtCore.qVersion())
        except Exception as exc:
            print("record: PyQt5 unavailable:", exc)
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
