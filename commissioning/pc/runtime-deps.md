# Runtime dependencies on the mill PC

Every version the mill PC needs, where it has to come from, and how to prove it is
there. The authority is the [mill runtime agreement](../../runtime/README.md); this
page is the PC-side view of it.

**Platform change, 17 December 2026.** Jacob moved both controller PCs to Debian 13:
the mill first, the lathe later from a rollback image. This page describes the
Debian 13 mill. `tools/check_mill_runtime.py` and `tools/setup_mill_venv.sh` now match
it. The pin files are deliberately unchanged: `lathe-constraints.txt` is a record of
the lathe's Debian 12 environment, not a mill target, and the two mill pins are pip
packages that do not move with the OS. `runtime/README.md` keeps its Bookworm trial
history below its Debian 13 banner, and this page remains the authority where they
disagree.

## The four layers

| Layer | Component | Pinned version | Source |
| --- | --- | --- | --- |
| OS | Debian | 13 trixie | Installer |
| OS | Interpreter `/usr/bin/python3` | 3.13.x | Debian `python3`. Record the exact version |
| Controller | LinuxCNC, with its `linuxcnc` and `hal` modules | 2.9.10 | [Pinned packages](linuxcnc-2.9.10/README.md) |
| Display | PyQt5 and system Qt | 5.15.x | Debian `python3-pyqt5` and Qt 5.15.15. Record the exact version |
| Display | JetBrains Mono / Inter / DejaVu Core | Debian 13 versions | Debian font packages. Record them, because they affect pixel layout |
| Mill GUI | NumPy | as pinned | `.venv-mill`, from [requirements-mill.txt](../../runtime/requirements-mill.txt) |
| Mill GUI | PyQtGraph | as pinned | `.venv-mill` |
| Tests only | pytest | 9.2.0 | `.venv-mill-test`, from [requirements-test.txt](../../runtime/requirements-test.txt) |
| Tests only | pytest-qt | 4.5.0 | `.venv-mill-test`. Mill-test only; the lathe does not have it |

The interpreter version is not a preference. LinuxCNC 2.9.10's `linuxcnc` and
`hal` modules are compiled for Debian 13's Python 3.13, and `linuxcnc-uspace`
declares `python3 (>= 3.13~), python3 (<< 3.14)`. A different interpreter cannot
load them.

[lathe-constraints.txt](../../runtime/lathe-constraints.txt) records the lathe's
Debian 12 pins. While the lathe stays on Debian 12, keep mill code importable on
Python 3.11 as well, so the lathe's later move to Debian 13 does not depend on the mill.

**Check in SIM before relying on it.** On Debian 12, pip's PyQt5 5.15.9 with
PyQtGraph crashed on Python 3.12. The mill uses Debian's own PyQt5 build, but the
GUI and its tests must still be run once on the Debian 13 stack before this PC is
signed off.

**Before locking a mill-only package,** record its version, licence, hash and Python
3.13 wheel availability. The lathe constraints are not a Trixie lock. The
conversational CAM application runs in its own environment and is qualified
separately, on Windows and Linux.

## Procedure

From a clone of this repository on the mill PC, after LinuxCNC 2.9.10 is installed
and configured:

`python3-pyqt5` is listed as a Debian dependency above but does not appear in the
commands below, because it does not need to: `linuxcnc-uspace` depends on it, so
step 7 of the install guide already brought in `python3-pyqt5` 5.15.11+dfsg-2
together with `qtopengl`, `qtsvg`, `qsci` and `sip`. Confirm rather than install:

~~~sh
dpkg-query -W -f='${binary:Package} ${Version}\n' 'python3-pyqt5*'
~~~

~~~sh
sudo apt install -y fonts-jetbrains-mono fonts-inter

tools/setup_mill_venv.sh
PYTHONNOUSERSITE=1 .venv-mill/bin/python -I tools/check_mill_runtime.py
PYTHONNOUSERSITE=1 .venv-mill/bin/python -I -m pip check

tools/setup_mill_venv.sh --test
PYTHONNOUSERSITE=1 .venv-mill-test/bin/python -I tools/check_mill_runtime.py --test
~~~

The environments are built from Debian's `/usr/bin/python3` **with system site
packages visible**, so Qt and the LinuxCNC bindings stay where Debian put them and
are never replaced by a pip copy. `PYTHONNOUSERSITE=1` and `-I` keep any stray
`~/.local` directory and inherited `PYTHONPATH` out of the result.

> **`pip check` cannot be clean on Debian 13.** Its sole complaint is:
>
> ~~~
> apt-listchanges 4.8 requires debconf, which is not installed.
> ~~~
>
> This is a false positive and nothing to do with the mill. `debconf.py` is
> present at `/usr/lib/python3/dist-packages/debconf.py` and imports fine, but
> `python3-debconf` ships no `.dist-info`/`.egg-info`, so pip cannot see it as a
> distribution — while `apt-listchanges` *does* ship metadata declaring
> `Requires-Dist: debconf`. It reproduces on `/usr/bin/python3 -m pip check` too,
> so it is neither caused by the virtual environment nor by
> `--system-site-packages`.
>
> **Resolved 2026-12-18 (Jacob's decision): `setup_mill_venv.sh` filters that one
> line and fails on anything else.** The check is not disabled, only made
> specific. It does two things together:
>
> * The line is matched **anchored at both ends and without pinning
>   apt-listchanges' version**, so a routine upgrade of that package cannot
>   resurrect the failure, while any other complaint — including a *different*
>   package claiming to need `debconf` — still exits 1.
> * The line is tolerated **only while `import debconf` actually works**. If
>   `debconf` is ever genuinely missing, the script says so and exits 1 rather
>   than waving through a real dependency break wearing a familiar message.
>
> This file is the **union of two independent fixes** written the same day —
> commissioning `9388529` (the anchored, version-agnostic pattern) and mill GUI
> `5bcc5b6` (the import guard) — settled on the GUI branch as `03b6c26` and taken
> here **verbatim**, byte for byte, so the two branches cannot drift. Change it in
> one place and copy it to the other.
>
> Verified on the mill PC against six cases: a clean check, the false positive
> alone, a future apt-listchanges version, the false positive *alongside* a real
> breakage, a different package wanting `debconf`, and `debconf` genuinely
> missing. The first three pass, the last three exit 1.
>
> Two consequences worth knowing. **`setup_mill_venv.sh` now exits 0**, and
> because the old failure killed the script under `set -e`, the final
> `check_mill_runtime.py` step inside it had never actually run before this fix —
> it had to be invoked by hand. **The bare `pip check` command in the block above
> still exits 1**, because it is raw pip with no filter. That is expected; read
> its output rather than its exit code.
>
> Do not drop the `pip check` step, and do not widen the filter pattern.

Record the setup script's exit code and the checker's exit code separately. Setup
can leave a populated environment behind after a failed check, and that
environment is not a qualified build. Keep the failing report for diagnosis and
fix the mismatch rather than editing the pins.

`--files-only` validates the pin files alone and needs no LinuxCNC installation;
it proves nothing about the PC.

## Rules this PC must not break

1. **Nothing with `pip --user`, and no `--break-system-packages`.** That is how the
   lathe reached its dependency set, and it is why the lathe cannot be rebuilt from
   a repository. The mill's mill-side dependencies live in `.venv-mill` only.
2. **No Conda or Miniforge.** On the lathe, Miniforge sits ahead of `/usr/bin` on
   `PATH`, so an interactive `python3` can differ from the one LinuxCNC is built for. Check with
   `which -a python3`; on a correct mill PC the first hit is `/usr/bin/python3`.
3. **No pip substitutes for Qt or LinuxCNC.** `pip install PyQt5` next to Debian's
   Qt produces two Qt builds and a plugin path fight. The bindings cannot be
   installed from pip at all.
4. **Do not change the lathe to make the mill agree.** If the versions disagree,
   rebuild the mill environment.
5. **Check actual import paths, not just version numbers.** System site packages
   are visible by design, so a module can come from a place you did not intend and
   still report the expected version.

## Verification

~~~sh
which -a python3
/usr/bin/python3 --version
/usr/bin/python3 -c 'import linuxcnc, hal; print(linuxcnc.__file__, hal.__file__)'
/usr/bin/python3 -c 'from PyQt5.QtCore import QT_VERSION_STR, PYQT_VERSION_STR; print(QT_VERSION_STR, PYQT_VERSION_STR)'
fc-list | grep -ciE 'jetbrainsmono|inter'
PYTHONNOUSERSITE=1 .venv-mill/bin/python -I -c 'import numpy, pyqtgraph; print(numpy.__version__, pyqtgraph.__version__)'
~~~

For a single record of interpreter, bindings and Qt:

~~~sh
/usr/bin/python3 -I - <<'PY'
import sys, linuxcnc, hal
from PyQt5 import QtCore
print(sys.executable, sys.version)
print(linuxcnc.__file__, hal.__file__)
print(QtCore.PYQT_VERSION_STR, QtCore.qVersion(), QtCore.__file__)
PY
~~~

Expected: `/usr/bin/python3` first on `PATH`; 3.13.x; both bindings under
`/usr/lib/python3/dist-packages`; PyQt5 5.15.x; both fonts present; NumPy and
PyQtGraph from the environment at the versions in `requirements-mill.txt`.

[files/check-pc-setup.sh](files/check-pc-setup.sh) runs the system-level half of
this. `tools/check_mill_runtime.py` is the authority for the environment half, and
it is the one to quote in a release record.

## A trap worth knowing

On Debian 12, `python3-matplotlib` 3.6.3 was built against NumPy 1 and failed on
import with NumPy 2 visible. The lathe works around it by shadowing Matplotlib in
`~/.local`. Debian 13 ships newer builds, but the venv's NumPy can still differ from
the one Debian's packages were built against. Review optional imports on the real
Debian 13 stack before release, as the runtime agreement requires, and never fix a
mismatch with `~/.local`.

Disk space is the other recurring one: a guest trial ran out of filesystem space
part-way through installing NumPy. Check free space on `/` and on the temporary
filesystem before building the environments.
