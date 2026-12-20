# Mill runtime agreement

**Current target** - Debian 13 (Trixie), PREEMPT_RT, LinuxCNC 2.9.10, system Python 3.13 and PyQt5. The [qualification procedure](../commissioning/pc/runtime-deps.md) supersedes the setup commands and version checks below. `tools/check_mill_runtime.py` and `tools/setup_mill_venv.sh` target Debian 13. Every trial result recorded below is a Bookworm result and stays tied to its original versions. Do not read the archived targets below as current.

## Archived Bookworm agreement and trials

The previous goal was to match the production lathe without changing it. Baseline [Industry CAM Engine ff97050](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/requirements-lathe.txt) and [runtime tests](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/tests/test_runtime_env.py). These are repository records. A live comparison is pending.

That baseline is the lathe's **Debian 12** set and it is planned to be replaced. The lathe's Debian 13 lock, procedure and blockers are in [`docs/migration/`](https://github.com/jacob-cnc/Industry-CAM-Engine/tree/main/docs/migration); when the lathe moves, this page's baseline links and the constraints file move with it.

| Layer | Target |
| --- | --- |
| Machine OS and interpreter | Debian 12, /usr/bin/python3 3.11.2 |
| Machine bindings | LinuxCNC 2.9.6 with its own linuxcnc and hal modules |
| Display | Debian PyQt5 5.15.9 and system Qt. Match JetBrains Mono 2.242+ds-3, Inter 4.0~beta7+ds-1 and DejaVu Core 2.37-6 for layout comparisons at 1920 × 1080, 96 DPI |
| Mill GUI dependencies | NumPy 2.4.5 and PyQtGraph 0.14.0 |
| Tests only | pytest 9.2.0. pytest-qt 4.5.0 is mill-test-only, validated by Claude at 81b32a8. |

## Isolation rules

- Keep the lathe installation, user packages, launchers and environment unchanged. No global installs, pip --user, system package overrides or shared writable environment. Use separate mill and mill-test virtual environments created from Debian /usr/bin/python3 with system site packages visible for the native bindings.
- Disable user site packages with PYTHONNOUSERSITE=1 and clear inherited PYTHONPATH and Qt plugin overrides in the mill launcher only. Invoke the mill interpreter explicitly. System packages remain visible, so check actual import paths. Do not install pip substitutes for Qt or LinuxCNC.
- Use [mill requirements](requirements-mill.txt) only inside a fresh mill environment. Use [test requirements](requirements-test.txt) in a separate disposable test environment. The [constraints](lathe-constraints.txt) preserve all 45 lathe pins and PyQt5 for shared packages. Do not install unrelated CAD/CAM packages. A mismatched visible Debian package must be reviewed before use.
- GUI 34df011 uses the mill requirement files. Its setup script prints a note and returns success if the final compatibility check fails. Run the independent checks below even after setup. [Proposal 207](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/adcdaa3c39aecb5d788a026e01b0e9f92e727947) propagates that failure and rejects unknown arguments. Explicitly select PyQt5 for pytest-qt. Other platforms can run mock tests but cannot attest machine parity.
- Before release, run the check below inside the mill environment, run pip check, and test the actual GUI with the expected fonts and LinuxCNC simulation. Review optional imports, especially older system Matplotlib builds with NumPy 2. Freeze tested mill-only additions separately. If versions disagree, rebuild the mill environment instead of changing the lathe.

From the repository root, run the following with the mill interpreter. The check only inspects the environment and imports modules. It does not connect to a controller.

    python tools/check_mill_runtime.py
    python -m pip check

Use --test for the additional test packages. Use --files-only to validate repository pin consistency without a LinuxCNC installation.

## Rehearsing setup on an isolated target

Use a fresh copy of the integrated source. SIM 206 predates proposal 207. Its recovery test used already installed packages. It did not establish Debian 12 parity. From the source root, use the appropriate pair of commands for each environment.

~~~sh
tools/setup_mill_venv.sh
PYTHONNOUSERSITE=1 .venv-mill/bin/python -I tools/check_mill_runtime.py

tools/setup_mill_venv.sh --test
PYTHONNOUSERSITE=1 .venv-mill-test/bin/python -I tools/check_mill_runtime.py --test
~~~

Record setup and check exit codes separately. A failed check can leave a populated environment. Keep its report for diagnosis and resolve the mismatch before treating it as a target build. A successful files-only check covers repository pins only.

## Bookworm binding rehearsal 208

[Guest transcript](bookworm-208.txt) records two separate disposable amd64 boots without a network interface or physical devices. The guest used Debian 12 package files in RAM with a separate test kernel. The shell script came from [207](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/adcdaa3), requirements and checker from f8531da. A non-root user ran the runtime setup in a fresh directory using PIP_NO_INDEX=1 and PIP_FIND_LINKS=/tmp/wheels.

The first guest lacked registered Python dependencies and could not unpack LinuxCNC with its package manager. Its missing controller bindings failed setup. The second used files extracted directly from the [Bookworm amd64 repository](https://linuxcnc.org/dists/bookworm/2.9-uspace/binary-amd64/Packages). The linuxcnc-uspace_2.9.6_amd64.deb SHA-256 matched the published index at `224773cb6fbbe2085507c0f724f42578da1d0b480c5f8a804357aac3479349ed`.

Python 3.11.2 created the environment. The three wheels installed and pip check passed. Independent isolated imports confirmed NumPy 2.4.5, PyQtGraph 0.14.0, PyQt5 5.15.9 and the Debian binding paths. Setup returned 1 because the package was unregistered. The import command returned 0. Neither trial ran a controller or qualified a desktop, real-time kernel or clean OS installation.

After the trial the checker was tightened to require [dpkg-query](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html) status installed, error flag ok and the target version. Seven synthetic records covered matching versions, unpacked, half-configured, reinstall-required, wrong version and absent data. Verification on a fully configured Debian target remains open.

## Configured Bookworm guest 209

A fresh Debian 12.15 amd64 slim filesystem in a disposable QEMU guest reached configured LinuxCNC 2.9.6. The guest had no NIC or machine connection. The test kernel and RAM-backed root are independent of the mill PC. See the [guest log](bookworm-209.txt) for the installer commands and outcomes.

The initial local bundle proposed downgrading liblzma5 and libpcre2-8-0. APT refused. Keep security updates when preparing an offline install. Match liblzma-dev and the libpcre2 development and runtime packages to the installed revisions. The second boot used Debian security builds 5.4.1-1+deb12u2 and 10.42-1+deb12u2 respectively. APT completed, dpkg reported installed ok 1:2.9.6, dpkg audit printed nothing and apt-get check succeeded.

The 4608 MiB guest then exhausted filesystem space during NumPy installation. Check free space on the environment and temporary filesystems before setup. Keep the original installation media available separately. A configured package alone does not qualify the GUI or physical controller.

Trial 209c passed on a fresh 6656 MiB guest. After APT checks the guest discarded its temporary copies of the debs. The same non-root setup installed the three wheels, passed pip check and verified Debian Qt, LinuxCNC and HAL alongside the mill environment’s NumPy and PyQtGraph. The existing system NumPy stayed in place. The setup script matches Claude’s adopted 91e3d9b. This covers the runtime environment only. The full GUI with a running 2.9.6 controller, test environment, desktop and target PC still need separate evidence.

## Windows export to Debian

Use the project integration archive for a combined system. For the standalone GUI trial, run the following from a clone containing the GUI commit. Extract on Linux to retain executable permissions.

~~~sh
git -c core.autocrlf=false archive --format=tar -o mill-gui.tar 1ac74f0
~~~

Trial 210 used a plain Windows Git tar export of 1ac74f0. Debian package installation succeeded, then /usr/bin/env reported an interpreter named bash followed by a carriage return and setup exited 127. Checking the archived setup script confirmed CRLF. The command above produced LF. The integration archive and replay tools already disable automatic conversion during export.

## Bookworm controller simulation 210c

[Observer, commands and log](bookworm-210.txt) document an offscreen launch of standalone GUI 1ac74f0 against installed LinuxCNC 2.9.6. Trial 210b passed setup with LF endings but Qt attempted X11 in a guest without a display. Trial 210c explicitly selected offscreen inside the guest-only interpreter wrapper. The observer checked the SIM launcher arguments and called the GUI entry point with a timer attached.

Three fresh connected snapshots (2, 3, 4) reported E-stop. The visible Qt window had eight tabs. Selecting M01 in Diagnostics displayed Drawing J, x-pos-cmd and LSX.4. The observer closed the window and LinuxCNC returned zero. No machine enable or motion was requested.

The controller reported a missing file while updating variables. The INI specifies sim.var. Restart persistence was not exercised. The two optional debug files were absent after normal exit. This covers startup and a single trace in POSIX non-realtime SIM. Desktop rendering, real-time performance and hardware remain open.

## SIM variable file on restart 211

[Two launches](bookworm-211.txt) used the adopted e10dd62 GUI and checker on Debian 12.15 with LinuxCNC 2.9.6. Both returned zero and the [210c observer](bookworm-210.txt) verified fresh E-stop snapshots and the M01 trace each time.

The first run had no sim.var, logged the variable link warning and created the file. While the controller was stopped the disposable fixture set parameter 5221 to 1.234500. The second run produced no link warning and rewrote the file with the seeded value intact. The rewritten file and backup matched each other. The seeded input and rewritten file had different hashes. This is evidence for numeric persistence only. Investigate a recurring warning or missing file in an established profile separately. Do not seed a machine profile from this trial.

## Bookworm test environment 212

[Setup and restart transcript](bookworm-212.txt) records a separate Debian 12.15 guest with LinuxCNC 2.9.6. The adopted e10dd62 setup with --test installed the pinned test dependencies and passed the runtime checker. The [controller readback](../docs/offline-recovery.md#bookworm-controller-restart-212) exercised only the opt-in restart case. The other 71 tests were deselected.
