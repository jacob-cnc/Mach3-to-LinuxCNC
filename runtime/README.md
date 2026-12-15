# Mill runtime agreement

Match the production lathe without changing it. Baseline [Industry CAM Engine ff97050](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/requirements-lathe.txt) and [runtime tests](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/tests/test_runtime_env.py). These are repository records. A live comparison is pending.

| Layer | Target |
| --- | --- |
| Machine OS and interpreter | Debian 12, /usr/bin/python3 3.11.2 |
| Machine bindings | LinuxCNC 2.9.6 with its own linuxcnc and hal modules |
| Display | Debian PyQt5 5.15.9 and system Qt. Match JetBrains Mono 2.242+ds-3, Inter 4.0~beta7+ds-1 and DejaVu Core 2.37-6 for layout comparisons at 1920 × 1080, 96 DPI |
| Mill GUI dependencies | NumPy 2.4.5 and PyQtGraph 0.14.0 |
| Tests only | pytest 9.2.0. pytest-qt is mill-only and needs an exact validated version before release. |

## Isolation rules

- Keep the lathe installation, user packages, launchers and environment unchanged. No global installs, pip --user, system package overrides or shared writable environment. Use separate mill and mill-test virtual environments created from Debian /usr/bin/python3 with system site packages visible for the native bindings.
- Disable user site packages with PYTHONNOUSERSITE=1 and clear inherited PYTHONPATH and Qt plugin overrides in the mill launcher only. Invoke the mill interpreter explicitly. System packages remain visible, so check actual import paths. Do not install pip substitutes for Qt or LinuxCNC.
- Use [mill requirements](requirements-mill.txt) only inside a fresh mill environment. Use [test requirements](requirements-test.txt) in a separate disposable test environment. The [constraints](lathe-constraints.txt) preserve all 45 lathe pins and PyQt5 for shared packages. Do not install unrelated CAD/CAM packages. A mismatched visible Debian package must be reviewed before use.
- Claude branch aec0ae6 currently permits Python 3.9+, PyQt5 >=5.15 and PyQtGraph >=0.13. Those ranges do not ensure parity. Replace broad setup guidance with these constraints when integrating the branch. Explicitly select PyQt5 for pytest-qt. Other platforms can run mock tests but cannot attest machine parity.
- Before release, run the check below inside the mill environment, run pip check, and test the actual GUI with the expected fonts and LinuxCNC simulation. Review optional imports, especially older system Matplotlib builds with NumPy 2. Freeze tested mill-only additions separately. If versions disagree, rebuild the mill environment instead of changing the lathe.

From the repository root, run the following with the mill interpreter. The check only inspects the environment and imports modules. It does not connect to a controller.

    python tools/check_mill_runtime.py
    python -m pip check

Use --test for the additional test packages. Use --files-only to validate repository pin consistency without a LinuxCNC installation.
