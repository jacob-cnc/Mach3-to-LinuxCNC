# Mill 3040 engineering manifest 127

**Hold for physical release** · 2026-12-16 · P10.1

This snapshot identifies the source used for the isolated SIM startup. It contains unapproved machine drafts. The Windows preview and Linux guest results cover different environments.

| Identity | Revision or SHA-256 |
| --- | --- |
| [Main](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a93853805e58c010f616de61c1c1a3e757dcd9e0) | `a93853805e58c010f616de61c1c1a3e757dcd9e0` |
| [GUI review 125](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/080f7e7d7d60bccc3f016ae1f871265e9e68760a) | `080f7e7d7d60bccc3f016ae1f871265e9e68760a` |
| Combined Git tree | `3eecfecb7dd583c92596aaaeb855046f98346e7e` |
| Mill-review.zip | `f3a1a0008df7310b7cb9f0fd37e53175b3099f4c900c98f6fccefa169501da5c` |
| review.json · 878 files | `9ea059566a2b6b959ecb886fd172117f0e40955a4fa5d3f346510a81fbe34051` |
| Original restore.pyz | `595ec5af34aa2fb0e8b1c356f282d5621f5ff9a195f0fc5814d7c30f3f4dbf7f` |

[Build and restore record](release-inventory.md#integrated-sim-review-127). The newer restore helper in b616ee0 was tested separately and is outside this snapshot.

## Controlled files

| Artifact | SHA-256 of archived bytes |
| --- | --- |
| [QElectroTech J](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/docs/hardware/schematics/qet/3040.qet) | `e83472a403318749c3b31a745eaf6c5ac510706eba17f1ad9d483a3a3a61495d` |
| [Printable J](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/docs/hardware/schematics/qet/3040-Review-J.pdf) | `aa2a59f9dc493f15b2e04e127066f8db0b2d1c9d1405bf9f91f1a8169e978023` |
| [Pin register](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/docs/hardware/io-register.md) | `24c763882f08f31ef2012f98a669d3121bf208b1d0ae9cf9f7c3f1ee2b2abacc` |
| [Wiring legend](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/docs/hardware/schematics/legend.md) | `8436d5f0c577a8e8fee351d52cfc55cdc30e60a508b2a7e461cd6207bdf75219` |
| [Path schedule](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/docs/hardware/schematics/paths.csv) | `8d61532834b16d8f0afc9448a4f116e2ed09ad6471af999f5036b927002a9825` |
| [GUI traces](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/080f7e7d7d60bccc3f016ae1f871265e9e68760a/docs/hardware/schematics/diagnostic-wiring.json) | `26a0737ae13707cc5367a8622a783ac23c6ba462dcc10c289d94a986f7c55a3f` |
| [Candidate pin report](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/reference/mesa/7i95t/7i95t_1pwmd.pin) | `5f28b4159a0a10b42dd287d61425c32b9fc6765b4503ab86b517472bf0d2cff8` |
| [Candidate image](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/reference/mesa/7i95t/7i95t_1pwmd.bin) | `0bb785ef9435f9fcfeb309228bdacd4663e9c23e0d9fbe5c158568813fd06db1` |
| [SIM profile](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/080f7e7d7d60bccc3f016ae1f871265e9e68760a/config/sim/industry-mill-sim.ini) | `46416410424fcf67fa1d966dde450ddd0544a713c8e53461bc46c1a39069f6cc` |
| [SIM HAL](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/080f7e7d7d60bccc3f016ae1f871265e9e68760a/config/sim/industry-mill-sim.hal) | `f396af3aaab3ed561dc6b6094a0b4a56cc8bf7a979d4dee2b02b2138516a89b7` |
| [Draft machine profile](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/080f7e7d7d60bccc3f016ae1f871265e9e68760a/config/live/industry-mill-live.ini) | `e5e883490fb43751e080e622ce1b9c9727fca078385be68fcde146d5b8dad293` |
| [Draft board mapping](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/080f7e7d7d60bccc3f016ae1f871265e9e68760a/config/live/hm2-7i95t.hal) | `f3623334f91895d3ee85a2a3b814e01c0c2bf4d10b8392654f6d1acd8e9034e6` |
| [Scale parameter template](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/a93853805e58c010f616de61c1c1a3e757dcd9e0/config/review/xyz-scales.ini.in) | `1aed593255863d63d3b08b11cb06ad0ba90ff27af7881ff49ae5d1ce453e9a63` |

## Evidence and limits

- [Windows offline preview 126](release-inventory.md#portable-windows-preview-126) launched after extraction. All 360 packaged files matched. Optional OpenGL was unavailable.
- [LinuxCNC 2.9.4 startup](sim-start-127.txt) verified the restored SIM display in E-stop with an offscreen observer. This did not exercise motion or the machine PC.
- [Scale model](hardware/linear-scales.md#discrete-5-µm-scale-model) and [probe runs](sim-probe-119.txt) are separate engineering trials. Neither establishes integrated machine performance.
- Both pumps remain manual. Reverse spindle operation, live probing and closed-loop motion remain unqualified. The 68 open drawing paths require disposition before release.

## Missing release records

| Record | Required evidence |
| --- | --- |
| Installed firmware | [Board identity and actual pin report](hardware/firmware.md) matched to the installed image |
| Approved parameters | [Survey](hardware/survey.md) and [axis review](hardware/axis-review.md), private export identifier and SHA-256, reviewer and date |
| As-built electrical | Signed terminal and I/O checks, drawing revision and deviations |
| Target runtime | Installed OS, kernel, LinuxCNC, NIC and real-time results, tested restore and rollback |
| P9 acceptance | Reference part, inspection, interrupted run, restart and endurance records against agreed tolerances |
| Release authority | Named approver, signed revision, exceptions and release date |

Keep this record immutable for review 127. Issue a new manifest for a different software tree or an approved machine release.
