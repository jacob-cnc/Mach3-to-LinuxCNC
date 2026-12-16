# Mill 3040 SIM recovery 206

**Offline review and simulation only.** Physical startup remains inhibited. Both pumps remain manual. The fitted panel and scale feedback await physical qualification.

## Source identity

- main `8ca7ca9306e39ec843536814d062c8d532de0735`
- gui `009500952339253df8f6620d467aa3c81a4e9d07`
- tree `fad7af83d68804f3e14ed746ac6f2eb04502b5bf`

The GUI snapshot pins the seven proposals in the [review queue](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9/agent-sync/gui-review.txt) at tree 562091e. This recovery branch does not imply adoption. Fetch codex/sim-review-206 and main. From a checkout of 8ca7ca9 run `python -B tools/integration_archive.py 8ca7ca9 0095009 NEW_FOLDER`. Two builds matched byte for byte on all three inner files.

## Restore

Extract local Mill-SIM-206.zip into a new folder. Check the restore.pyz digest before execution. Follow the [restore steps](release-inventory.md#restore-the-integrated-source-without-git) using the review.json digest here. The restored README predates this manifest. Use this record for package identity.

| File | SHA-256 |
|---|---|
| Mill-SIM-206.zip | `79ae58b80e6e5b992c28ac2ac0bf6b6ede081846a14ec43c629ae7b08cb56576` |
| Mill-review.zip | `c1fcb95b169ab21080351935197b96d238ac2eb2a6d199c135b9ac70ed0d7c72` |
| restore.pyz | `5876f42a12f10e8bb3e366ee6f339dffc0ec1318cae0b63881f8d45eb867d3df` |
| review.json | `e4af9b33e5f3e425043ff0283682cb94b3a86f043c685a60684b533ae216bf13` |

## Selected files

The complete inventory records sizes, modes and hashes for 937 files. Candidate firmware and LIVE drafts are unqualified.

| Path | SHA-256 |
|---|---|
| [docs/hardware/schematics/qet/3040.qet](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/docs/hardware/schematics/qet/3040.qet) | `e83472a403318749c3b31a745eaf6c5ac510706eba17f1ad9d483a3a3a61495d` |
| [docs/hardware/schematics/qet/3040-Review-J.pdf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/docs/hardware/schematics/qet/3040-Review-J.pdf) | `aa2a59f9dc493f15b2e04e127066f8db0b2d1c9d1405bf9f91f1a8169e978023` |
| [docs/hardware/schematics/legend.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/docs/hardware/schematics/legend.md) | `a9c73a2aa103cc2b8047b05429a784731ea6865f1763753783fd7a6a8e7d6ade` |
| [docs/hardware/schematics/paths.csv](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/docs/hardware/schematics/paths.csv) | `8d61532834b16d8f0afc9448a4f116e2ed09ad6471af999f5036b927002a9825` |
| [docs/hardware/io-register.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/docs/hardware/io-register.md) | `24c763882f08f31ef2012f98a669d3121bf208b1d0ae9cf9f7c3f1ee2b2abacc` |
| [docs/hardware/schematics/diagnostic-wiring.json](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/docs/hardware/schematics/diagnostic-wiring.json) | `26a0737ae13707cc5367a8622a783ac23c6ba462dcc10c289d94a986f7c55a3f` |
| [reference/mesa/7i95t/7i95t_1pwmd.pin](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/reference/mesa/7i95t/7i95t_1pwmd.pin) | `5f28b4159a0a10b42dd287d61425c32b9fc6765b4503ab86b517472bf0d2cff8` |
| [reference/mesa/7i95t/7i95t_1pwmd.bin](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/reference/mesa/7i95t/7i95t_1pwmd.bin) | `0bb785ef9435f9fcfeb309228bdacd4663e9c23e0d9fbe5c158568813fd06db1` |
| [config/sim/industry-mill-sim.ini](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/009500952339253df8f6620d467aa3c81a4e9d07/config/sim/industry-mill-sim.ini) | `46416410424fcf67fa1d966dde450ddd0544a713c8e53461bc46c1a39069f6cc` |
| [config/sim/mill-panel-sim.hal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/009500952339253df8f6620d467aa3c81a4e9d07/config/sim/mill-panel-sim.hal) | `459216830e4da484e58d0efa75a76a7d38c83ef7191f24d15c742c841f5d1ac0` |
| [config/live/industry-mill-live.ini](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/009500952339253df8f6620d467aa3c81a4e9d07/config/live/industry-mill-live.ini) | `e5e883490fb43751e080e622ce1b9c9727fca078385be68fcde146d5b8dad293` |
| [config/live/hm2-7i95t.hal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/009500952339253df8f6620d467aa3c81a4e9d07/config/live/hm2-7i95t.hal) | `f3623334f91895d3ee85a2a3b814e01c0c2bf4d10b8392654f6d1acd8e9034e6` |
| [config/review/xyz-scales.ini.in](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/config/review/xyz-scales.ini.in) | `1aed593255863d63d3b08b11cb06ad0ba90ff27af7881ff49ae5d1ce453e9a63` |
| [runtime/requirements-mill.txt](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/runtime/requirements-mill.txt) | `046382ca41ab20c2ffa1e56ccd1583ef2e1c0c58e210038e95f4001c0c49d28a` |
| [machine/live_backend.py](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/009500952339253df8f6620d467aa3c81a4e9d07/machine/live_backend.py) | `95a5bfb3f27e5fa0d372e419a27d2f93a25a2d3ee83854ae9ec7d13da8251c9c` |
| [gui/edit/edit_tab.py](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/009500952339253df8f6620d467aa3c81a4e9d07/gui/edit/edit_tab.py) | `f7137dacb988e27a1198f51558965b02a960e7fceb5f73d143c06ee7d22b67f0` |
| [tests/sim/test_sim_integration.py](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/009500952339253df8f6620d467aa3c81a4e9d07/tests/sim/test_sim_integration.py) | `b384cb6c14b7a0b3a058f93805e4be5e9d4d6554983a7c3b741e2234ca5cd2e3` |
| [tools/scale_fit.py](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/tools/scale_fit.py) | `02807319404f8417ce9136aec2ac73f5d51c75761f8de849b9e45e198a70089f` |
| [docs/hardware/scale-fit.csv](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/8ca7ca9306e39ec843536814d062c8d532de0735/docs/hardware/scale-fit.csv) | `d0903e87d347647b8144f48df72a0c31a5b2bfea8fe19e449b74da9e5aaf538c` |

## Restore evidence

Windows restored the outer transfer and verified 937 files. A network-disabled Debian guest restored the three inner files as an ordinary user. [Startup transcript](sim-start-206.txt) records the drawing checks, CAM digest comparison and LinuxCNC startup. Five launch scripts passed executable and syntax checks. The offscreen GUI opened in E-stop with eight tabs and M01 and LSX.4 diagnostics. LinuxCNC exited zero. Two optional debug files were absent.

[Probe monitoring trial 205](sim-probe-205.txt) ran on the same GUI tree separately. This restore used preinstalled dependencies. Bare installation, hardware response and [physical release records](manifest-127.md#missing-release-records) remain open.
