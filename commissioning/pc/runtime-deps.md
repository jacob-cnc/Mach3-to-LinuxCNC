# Mill PC runtime qualification

**Selected target, 2026-12-16.** Debian 13 Trixie amd64, PREEMPT_RT, LinuxCNC 2.9.10, system Python 3.13 and Debian PyQt5. Qualify the mill first. Jacob owns the later production lathe migration and rollback image. No machine migration or Trixie acceptance is recorded here.

## Package source and version

Use the [official Trixie PREEMPT_RT download](https://linuxcnc.org/downloads/) and its signed Trixie 2.9-uspace source. The installer image may predate 2.9.10. Confirm version and origin before relying on the installation. For a plain Debian install follow the [upstream repository instructions](https://linuxcnc.org/docs/html/getting-started/updating-linuxcnc.html) for the matching release. The [Trixie amd64 index](https://www.linuxcnc.org/dists/trixie/2.9-uspace/binary-amd64/Packages.gz) lists all three packages at 1:2.9.10. Index inspection does not prove a working installation.

After refreshing authenticated package metadata, inspect candidates and simulate the transaction on the mill image.

~~~sh
apt-cache policy linuxcnc-uspace linuxcnc-uspace-dev linuxcnc-doc-en
apt-get -s install linuxcnc-uspace=1:2.9.10 linuxcnc-uspace-dev=1:2.9.10 linuxcnc-doc-en=1:2.9.10
~~~

Confirm all three versions originate from Trixie and investigate unexpected removals or downgrades. On the new mill image only, install the reviewed versions if needed.

~~~sh
sudo apt-get install linuxcnc-uspace=1:2.9.10 linuxcnc-uspace-dev=1:2.9.10 linuxcnc-doc-en=1:2.9.10
~~~

## Verification

~~~sh
cat /etc/os-release
uname -a
dpkg-query -W -f='${Package} ${Status} ${Version}\n' linuxcnc-uspace linuxcnc-uspace-dev linuxcnc-doc-en python3 python3-pyqt5
/usr/bin/python3 -I - <<'PY'
import sys, linuxcnc, hal
from PyQt5 import QtCore
print(sys.executable, sys.version)
print(linuxcnc.__file__, hal.__file__)
print(QtCore.PYQT_VERSION_STR, QtCore.qVersion(), QtCore.__file__)
PY
command -v halcompile
~~~

Record configured status and exact package versions, RT kernel, [Debian Python 3.13](https://packages.debian.org/trixie/python3), distribution module paths and [PyQt5](https://packages.debian.org/trixie/python3-pyqt5). A matching Python minor version alone cannot establish correct bindings. Verify the environment again after updates.

## GUI and CAM

- Keep system Python clean. Use separate mill runtime and test virtual environments built from /usr/bin/python3 with system packages visible. No user-site installs, Conda shadowing, replacement Qt builds or pip substitutes for controller bindings.
- Record versions, licenses, hashes and wheel availability for mill-only packages before locking. Recheck NumPy, PyQtGraph, pytest-qt, font availability and optional native modules. Run pip check in each environment and record actual import paths. Do not assume the lathe constraints are a Trixie lock.
- CAM runs independently. Qualify its Windows and Linux packaging separately. Check JetBrains Mono, Inter and DejaVu, window placement and all required controls at 15.6 inches, 1920 x 1080, 96 logical DPI. Return from scaled or larger monitors without manual resizing.
- Rehearse isolated installation, offline recovery and fresh LinuxCNC SIM checks. Record latency and poll age at idle and under heavy CAM work before sign-off. Real-time core exclusions must match the detected machine. Preserve the existing hardware inhibit.

## Legacy assets

Do not apply files/linuxcnc-uspace.list, files/00-linuxcnc-pin.pref, files/fetch-linuxcnc-2.9.6.sh or the archived Bookworm debs. The PC checker, tools/check_mill_runtime.py and related setup flow still require a Trixie port and independent verification. Do not treat an old pass or an expected version failure as a Trixie result. Historical [guest trials](../../runtime/README.md#bookworm-binding-rehearsal-208) and the [lathe survey](lathe-pc-survey.md) retain their original versions.
