# Mill SIM transfer 228

This source bundle pairs the adopted operator interface with the wiring atlas. Physical startup remains inhibited. Both pumps are manual.

## P10.1 controlled files

The outer transfer digest and both inner inventory and source archive digests matched the records below. All 961 file names, sizes and SHA-256 values matched review.json. Each link below points to a source commit whose file bytes matched the archived copy. The later Windows preview 239 and current review queue are separate builds.

The Mesa pin file and binary are candidates only. The live INI, HAL and scale template are unapproved drafts. Keep release open pending installed firmware identification, as-built wiring, approved axis and spindle parameters, measured reference job results, target restoration and owner sign-off. Record those in a new release manifest under [change control](release-inventory.md#p103-change-ownership-and-retest).

| Archived file | SHA-256 |
| --- | --- |
| [docs/hardware/schematics/qet/3040.qet](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/docs/hardware/schematics/qet/3040.qet) | `e83472a403318749c3b31a745eaf6c5ac510706eba17f1ad9d483a3a3a61495d` |
| [docs/hardware/schematics/qet/3040-Review-J.pdf](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/docs/hardware/schematics/qet/3040-Review-J.pdf) | `aa2a59f9dc493f15b2e04e127066f8db0b2d1c9d1405bf9f91f1a8169e978023` |
| [docs/hardware/schematics/legend.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/docs/hardware/schematics/legend.md) | `e3f73d9bcd75a1f4323d3b8f9ce8f738e1c32224bfddcbd0d76dec40044540ea` |
| [docs/hardware/schematics/paths.csv](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/docs/hardware/schematics/paths.csv) | `8d61532834b16d8f0afc9448a4f116e2ed09ad6471af999f5036b927002a9825` |
| [docs/hardware/io-register.md](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/docs/hardware/io-register.md) | `24c763882f08f31ef2012f98a669d3121bf208b1d0ae9cf9f7c3f1ee2b2abacc` |
| [docs/hardware/schematics/diagnostic-wiring.json](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/docs/hardware/schematics/diagnostic-wiring.json) | `26a0737ae13707cc5367a8622a783ac23c6ba462dcc10c289d94a986f7c55a3f` |
| [reference/mesa/7i95t/7i95t_1pwmd.pin](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/reference/mesa/7i95t/7i95t_1pwmd.pin) | `5f28b4159a0a10b42dd287d61425c32b9fc6765b4503ab86b517472bf0d2cff8` |
| [reference/mesa/7i95t/7i95t_1pwmd.bin](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/reference/mesa/7i95t/7i95t_1pwmd.bin) | `0bb785ef9435f9fcfeb309228bdacd4663e9c23e0d9fbe5c158568813fd06db1` |
| [config/sim/industry-mill-sim.ini](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/cc6318c97d7c89a3e101b8699eedff780e1e880b/config/sim/industry-mill-sim.ini) | `46416410424fcf67fa1d966dde450ddd0544a713c8e53461bc46c1a39069f6cc` |
| [config/sim/mill-panel-sim.hal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/cc6318c97d7c89a3e101b8699eedff780e1e880b/config/sim/mill-panel-sim.hal) | `459216830e4da484e58d0efa75a76a7d38c83ef7191f24d15c742c841f5d1ac0` |
| [config/live/industry-mill-live.ini](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/cc6318c97d7c89a3e101b8699eedff780e1e880b/config/live/industry-mill-live.ini) | `e5e883490fb43751e080e622ce1b9c9727fca078385be68fcde146d5b8dad293` |
| [config/live/hm2-7i95t.hal](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/cc6318c97d7c89a3e101b8699eedff780e1e880b/config/live/hm2-7i95t.hal) | `f3623334f91895d3ee85a2a3b814e01c0c2bf4d10b8392654f6d1acd8e9034e6` |
| [config/review/xyz-scales.ini.in](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/config/review/xyz-scales.ini.in) | `1aed593255863d63d3b08b11cb06ad0ba90ff27af7881ff49ae5d1ce453e9a63` |
| [runtime/requirements-mill.txt](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/dc17f54217f636ea5ed0e0683186e04a89496700/runtime/requirements-mill.txt) | `046382ca41ab20c2ffa1e56ccd1583ef2e1c0c58e210038e95f4001c0c49d28a` |

## SIM draft conflicts 232

[Selected serial output](../runtime/bookworm-232.txt) from a network-disabled Debian 12.15 guest with LinuxCNC 2.9.6. The guest verified the 961 files below, installed the isolated runtime and started a temporary copy of config/sim through tests.sim_session. The GUI ran offscreen. The guest ran the [separate test script](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/c425b6025ae014169b20c78fffc60c71902b09b4/tools/sim_draft_conflicts.py) with Git blob ba06d9aa71ae61dd4dfe9363747fc17f747bc90f. No application code was overlaid.

| Editor | GUI write | External SIM edit | Observed recovery |
| --- | --- | --- | --- |
| Tools T3 | Z 1.75 in | Z 2 in | Save disabled during conflict. Reload restored the new Z. |
| Offsets G54 | X 0.5 in, Y 0.25 in, Z -0.1 in | X 1.5 in | Set disabled during conflict. Reload displayed the new X. |

The GUI's own readbacks did not trigger false conflicts. Both external conflicts persisted until Reload. The tool Z and offset X entries matched within 1e-9 inch. The test and controller both exited zero.

The preceding guest rejected the first external command after a slow screen capture with stale data. The revised fixture waits for a new eligible snapshot before sending once and requires a later fresh, stationary snapshot with the expected edit. Controller guards and thresholds are unchanged. This covers conflict handling within one session. It does not establish persistence after a restart or physical accuracy.

| Source | Git object |
| --- | --- |
| Main | dc17f54217f636ea5ed0e0683186e04a89496700 |
| GUI and SIM | cc6318c97d7c89a3e101b8699eedff780e1e880b |
| Combined tree | 40708e265c35cf76adb645c47a53f0795eff7f02 |

## Restore the transfer in one command

From the trusted main checkout use Python 3.11 and a new destination. The local archive is in the adjacent outputs folder. The helper verifies the outer ZIP before running its inner restore program. It installs no dependencies and starts no controller.

~~~sh
python -B tools/restore_bundle.py --sha256 86e6f60f72ec1b3786ed77a2cca81211456fcceb7094b218c2e3c1fd96e87800 ../Mill-SIM-228.zip ../Restored228
~~~

| File | SHA-256 |
| --- | --- |
| tools/restore_bundle.py | 08c34e258da7f19f0d9d4a8a3502a30702d0b4d61a3bc7cb6f7e09f831868e33 |
| review.json | b7a78d187a60d4119edcfcd2d4c8ede94271d4feed994eec2a6f40f8d2ec28ac |
| restore.pyz | 5876f42a12f10e8bb3e366ee6f339dffc0ec1318cae0b63881f8d45eb867d3df |
| Mill-review.zip | 610aafb639c99ca4a0c5d065fef3f146ba7f3b4d5b0f39d40aa4103096595a2f |

## Windows restore and CAM rehearsal

961 files verified after extraction. From the restored root using the offline Qt environment with QT_QPA_PLATFORM=offscreen, these checks passed.

~~~sh
python -B tools/check_cam_editor.py . --restart -v
python -B tools/check_cam_editor.py . --run-digest --restart EditorReview.test_retained_sim_selection
python -B tools/check_plate_cycles.py --feed-edits
python -B docs/hardware/schematics/qet/check.py
python -B docs/hardware/schematics/legend.py --hal config/live/hm2-7i95t.hal
~~~

Eight offline editor cases passed. The separate Run digest comparison matched the four retained programs to historical SIM evidence across two mock processes. Four edited plate outputs passed the cycle check. The drawing checks covered 16 QET folios, 96 conductors and 68 open paths, plus 21 XYZ endpoint sets and scale bindings. These checks provide no new physical or controller motion evidence. See the [earlier shift rehearsal](manifest-213.md#restored-debian-shift) for the previous controller run.
