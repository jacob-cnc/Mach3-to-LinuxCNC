"""Runtime deps must match the lathe (Industry CAM Engine) so the two GUIs can
share one interpreter without either changing the other (owner, 2026-12-15).

LATHE_LOCK mirrors Industry-CAM-Engine requirements-lathe.txt at ff97050 plus
its Debian PyQt5. If the lathe lock changes, update both together.
"""

import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
LATHE_PYTHON = (3, 11)
LATHE_LOCK = {"pyqt5": "5.15.9", "pyqtgraph": "0.14.0", "numpy": "2.4.5", "pytest": "9.2.0"}
MILL_ONLY_ALLOWED = {"pyqt5-qt5", "pytest-qt", "pyinstaller"}   # Windows/dev/build only


def pins(name):
    out = {}
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\s*([A-Za-z0-9_.-]+)\s*==\s*([^\s;#]+)", line)
            if m:
                out[m.group(1).lower()] = m.group(2)
    return out


def test_runtime_pins_equal_lathe_lock():
    runtime = pins("requirements.txt")
    for pkg, ver in runtime.items():
        if pkg in MILL_ONLY_ALLOWED:
            continue
        assert pkg in LATHE_LOCK, f"{pkg} is not in the lathe set"
        assert ver == LATHE_LOCK[pkg], f"{pkg} {ver} != lathe {LATHE_LOCK[pkg]}"


def test_dev_and_build_add_nothing_else():
    for f in ("requirements-dev.txt", "requirements-build.txt"):
        for pkg, ver in pins(f).items():
            assert pkg in MILL_ONLY_ALLOWED or LATHE_LOCK.get(pkg) == ver, (f, pkg)


def test_code_runs_on_lathe_python():
    assert sys.version_info[:2] >= LATHE_PYTHON
