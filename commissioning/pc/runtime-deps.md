# Runtime dependencies on the mill PC

Every version this repository already pins, where it has to come from, and how to
prove it is there. The authority is the
[mill runtime agreement](../../runtime/README.md); this page is the PC-side view of
it and adds nothing new.

## The four layers

| Layer | Component | Pinned version | Source |
| --- | --- | --- | --- |
| OS | Debian | 12 bookworm | Installer |
| OS | Interpreter `/usr/bin/python3` | 3.11.2 | Debian `python3` 3.11.2-1+b1 |
| Controller | LinuxCNC, with its `linuxcnc` and `hal` modules | 2.9.6 | [Pinned packages](linuxcnc-2.9.6/README.md) |
| Display | PyQt5 and system Qt | 5.15.9 | Debian `python3-pyqt5` 5.15.9+dfsg-1 |
| Display | JetBrains Mono / Inter / DejaVu Core | 2.242+ds-3 / 4.0~beta7+ds-1 / 2.37-6 | Debian font packages |
| Mill GUI | NumPy | 2.4.5 | `.venv-mill`, from [requirements-mill.txt](../../runtime/requirements-mill.txt) |
| Mill GUI | PyQtGraph | 0.14.0 | `.venv-mill` |
| Tests only | pytest | 9.2.0 | `.venv-mill-test`, from [requirements-test.txt](../../runtime/requirements-test.txt) |
| Tests only | pytest-qt | 4.5.0 | `.venv-mill-test`. Mill-test only; the lathe does not have it |

The interpreter version is not a preference. LinuxCNC 2.9.6's `linuxcnc` and `hal`
modules are compiled for Debian 12's Python 3.11, and `linuxcnc-uspace` declares
`python3 (<< 3.12)`. A different interpreter cannot load them.

[lathe-constraints.txt](../../runtime/lathe-constraints.txt) holds all 45 lathe
pins and PyQt5 as constraints. It is not an install list — it exists so that a
shared package cannot be resolved to a version the lathe does not run.

## Procedure

From a clone of this repository on the mill PC, after LinuxCNC 2.9.6 is installed
and configured:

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
   `PATH`, so an interactive `python3` is 3.13 while LinuxCNC runs 3.11. Check with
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

Expected: `/usr/bin/python3` first on `PATH`; 3.11.2; both bindings under
`/usr/lib/python3/dist-packages`; PyQt5 5.15.9; both fonts present; NumPy 2.4.5
and PyQtGraph 0.14.0 from the environment.

[files/check-pc-setup.sh](files/check-pc-setup.sh) runs the system-level half of
this. `tools/check_mill_runtime.py` is the authority for the environment half, and
it is the one to quote in a release record.

## A trap worth knowing

Debian's `python3-matplotlib` 3.6.3 is built against NumPy 1. With NumPy 2 visible
it fails on import. The lathe works around it by shadowing Matplotlib in `~/.local`
with 3.10.9. The mill must not do that, so if anything in the mill GUI reaches for
system Matplotlib it will fail in a way that looks unrelated. Review optional
imports before release, as the runtime agreement requires.

Disk space is the other recurring one: a guest trial ran out of filesystem space
part-way through installing NumPy. Check free space on `/` and on the temporary
filesystem before building the environments.
