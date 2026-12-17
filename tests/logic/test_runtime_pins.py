"""Mill dependency pins (Jacob, 2026-12-17: Debian 13, Python 3.13, LinuxCNC
2.9.10, PyQt5 5.15.11). Runs the runtime checker in --files-only mode and checks
the Windows bundle pins against the same mill target."""

import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_mill_runtime as target  # noqa: E402

WIN_ONLY = {"pyqt5-qt5", "pyinstaller"}   # never installed on the machine PC


def pins(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\s*([A-Za-z0-9_.-]+)\s*==\s*([^\s;#]+)", line)
            if m:
                out[m.group(1).lower()] = m.group(2)
    return out


def test_runtime_checker_files_only():
    r = subprocess.run([sys.executable, "tools/check_mill_runtime.py", "--files-only"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_windows_bundle_pins_match_the_mill_target():
    want = {k.lower(): v for k, v in {**target.PINS, **target.TEST_PINS}.items()}
    seen = set()
    for f in ("requirements-windows.txt", "requirements-windows-test.txt"):
        for pkg, ver in pins(os.path.join(ROOT, "packaging", f)).items():
            if pkg in WIN_ONLY:
                continue
            assert want.get(pkg) == ver, (f, pkg, ver, want.get(pkg))
            seen.add(pkg)
    assert seen == set(want)


def test_target_is_debian_13():
    assert target.DEBIAN == "13" and target.PYTHON == (3, 13) and target.LINUXCNC == "2.9.10"
