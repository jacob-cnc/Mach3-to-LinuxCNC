# Mill 3040 engineering manifest 190

**Simulation and offline review only. Physical release is on hold.** This package contains candidate firmware and unapproved machine drafts. No installed image, wiring, limits or tuning have been qualified.

## Source identity

- main `9ff6ae9115b9572db0a7460a54d3c80dada19e86`
- gui `00ffffe242184d006e6af29a61972968ec4d4ebf`
- tree `a493975e4e670ce3daf62d75436f0fb7dcd7db30`

GUI tree e83c689a2b02efd79ed75712ad4a46627b76df4f combines aaa1030 and proposals 178 and 187. The integration adds main's drawings, tools and evidence. Fetch branch codex/sim-review-190 to obtain the pinned GUI merge. Rebuild from main 9ff6ae9 with `python -B tools/integration_archive.py 9ff6ae9 00ffffe NEW_FOLDER`. Two builds here matched byte for byte on all three inner files.

## Transfer and recovery

Extract the local Mill-SIM-190.zip once. Verify the helper hash before running it. Use the [restore instructions](release-inventory.md#restore-the-integrated-source-without-git) with the review.json digest below and a new destination path.

| File | SHA-256 |
| --- | --- |
| Mill-SIM-190.zip | `6c1b7f18908a67dd25f3b19d43a0593a73427ad9d609b40e45bdc034a11a1d82` |
| Mill-review.zip | `1edbad768bddb7dcd83e4a4625fae0dc15935c1fb46949f2334fcfb36d27b017` |
| restore.pyz | `5876f42a12f10e8bb3e366ee6f339dffc0ec1318cae0b63881f8d45eb867d3df` |
| review.json | `61acbdba5ed71608b679f97e2d0c24723fb9425142872d0bd1c0d043e82c49f2` |

## Controlled files

The 926-entry review.json contains all paths, modes, sizes and hashes. Candidate Mesa data is included for comparison only.

| Archived path | SHA-256 |
| --- | --- |
| [docs/hardware/schematics/qet/3040.qet](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/docs/hardware/schematics/qet/3040.qet) | `e83472a403318749c3b31a745eaf6c5ac510706eba17f1ad9d483a3a3a61495d` |
| [docs/hardware/schematics/qet/3040-Review-J.pdf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/docs/hardware/schematics/qet/3040-Review-J.pdf) | `aa2a59f9dc493f15b2e04e127066f8db0b2d1c9d1405bf9f91f1a8169e978023` |
| [docs/hardware/schematics/legend.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/docs/hardware/schematics/legend.md) | `8308716bc945c0ba66af3e7235c72011b66d5596bcee718edf72bfa010c0e68f` |
| [docs/hardware/schematics/paths.csv](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/docs/hardware/schematics/paths.csv) | `8d61532834b16d8f0afc9448a4f116e2ed09ad6471af999f5036b927002a9825` |
| [docs/hardware/io-register.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/docs/hardware/io-register.md) | `24c763882f08f31ef2012f98a669d3121bf208b1d0ae9cf9f7c3f1ee2b2abacc` |
| [docs/hardware/schematics/diagnostic-wiring.json](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/docs/hardware/schematics/diagnostic-wiring.json) | `26a0737ae13707cc5367a8622a783ac23c6ba462dcc10c289d94a986f7c55a3f` |
| [reference/mesa/7i95t/7i95t_1pwmd.pin](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/reference/mesa/7i95t/7i95t_1pwmd.pin) | `5f28b4159a0a10b42dd287d61425c32b9fc6765b4503ab86b517472bf0d2cff8` |
| [reference/mesa/7i95t/7i95t_1pwmd.bin](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/reference/mesa/7i95t/7i95t_1pwmd.bin) | `0bb785ef9435f9fcfeb309228bdacd4663e9c23e0d9fbe5c158568813fd06db1` |
| [config/sim/industry-mill-sim.ini](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/00ffffe242184d006e6af29a61972968ec4d4ebf/config/sim/industry-mill-sim.ini) | `46416410424fcf67fa1d966dde450ddd0544a713c8e53461bc46c1a39069f6cc` |
| [config/sim/mill-panel-sim.hal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/00ffffe242184d006e6af29a61972968ec4d4ebf/config/sim/mill-panel-sim.hal) | `459216830e4da484e58d0efa75a76a7d38c83ef7191f24d15c742c841f5d1ac0` |
| [config/live/industry-mill-live.ini](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/00ffffe242184d006e6af29a61972968ec4d4ebf/config/live/industry-mill-live.ini) | `e5e883490fb43751e080e622ce1b9c9727fca078385be68fcde146d5b8dad293` |
| [config/live/hm2-7i95t.hal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/00ffffe242184d006e6af29a61972968ec4d4ebf/config/live/hm2-7i95t.hal) | `f3623334f91895d3ee85a2a3b814e01c0c2bf4d10b8392654f6d1acd8e9034e6` |
| [config/review/xyz-scales.ini.in](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/config/review/xyz-scales.ini.in) | `1aed593255863d63d3b08b11cb06ad0ba90ff27af7881ff49ae5d1ce453e9a63` |
| [runtime/requirements-mill.txt](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/9ff6ae9115b9572db0a7460a54d3c80dada19e86/runtime/requirements-mill.txt) | `046382ca41ab20c2ffa1e56ccd1583ef2e1c0c58e210038e95f4001c0c49d28a` |

## Restore results and limits

Windows verified all 926 files from the outer transfer. A separate network-disabled Linux guest restored the three inner files as a non-root user and verified 926 source files. Five launch scripts passed executable and shell syntax checks. QET schedule and legend checks, 15 XYZ net comparisons and four archived feed-edit transcript comparisons passed. No CAM programs were dispatched during restore.

The [guest transcript](sim-start-190.txt) records the SIM launcher with the [offscreen observer](sim-start-127.py.txt). It saw three fresh snapshots in E-stop, eight tabs and the M01 drawing trace through LSX.4. LinuxCNC exited zero. Two optional debug text files were absent. This tests restored sources against preinstalled guest dependencies. A bare target installation, its desktop and real-time behavior remain untested.

Separate evidence includes [shift 187](measurement-record.md#p91-interrupted-sim-shift-187), [Windows preview 188](release-inventory.md#windows-offline-preview-188) and [edited controller runs 184](cam/README.md#full-controller-cycles-184). The latter used aaa1030. The 7I73 profile remains absent. Both pumps remain manual. All [missing release records](manifest-127.md#missing-release-records) still require machine or owner evidence.
