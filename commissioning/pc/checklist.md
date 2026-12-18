# PC commissioning checklist

Sign-off for the mill controller PC. Tick an item only when it has been checked on
the mill PC itself, and record the value next to it where the item asks for one.
Nothing here releases machine motion; the [machine checklist](../README.md)
governs that.

## Record

- [x] EliteDesk model, product number and serial recorded. EliteDesk 800 G2 DM 65W, product number W7P30UP#ABA, board 8056. Serial is on the machine's commissioning sheet, not in this public repository. See [records/hardware-2026-12-18.md](records/hardware-2026-12-18.md).
- [x] BIOS version and date recorded, before and after any update. N21 Ver. 02.63, build date 2024-03-14. **No update applied**: 02.63 is the newest N21 BIOS HP publishes for this model (SoftPaq sp152286, effective 2024-05-13), so before and after are the same.
- [x] CPU model, physical cores and hyper-threading state recorded from `lscpu --extended`. Core i5-6500, 4 physical cores, **no hyper-threading** — the part does not have it. CPU *n* on CORE *n* for all four, so there are no sibling pairs.
- [x] Memory, disk model and capacity recorded. 16 GB as 2 x 8 GB Samsung DDR4-2133 (dual channel, DIMM1 and DIMM3); KIOXIA KBG50ZNS512G 512 GB NVMe, the only drive.
- [x] Every network interface recorded with its name, MAC and controller from `lspci` and `ip -br link`. `eno1` Intel I219-LM (`8086:15b7`) and `wlp1s0` Intel Wireless 8260 (`8086:24f3`) — **one wired port, not two**. MACs are on the commissioning sheet, not in this public repository.
- [x] Graphics controller recorded from `lspci`. Intel HD Graphics 530 (`8086:1912` rev 06), integrated, no discrete card.
- [ ] BIOS pages photographed after the settings were applied. **Jacob to do** — the settings were read and written through `hp-bioscfg` sysfs rather than the setup menus, so the dumps in [records/](records/) are the machine-readable equivalent; photographs still want taking for the paper record.

## BIOS

- [ ] [Suggested settings](bios-elitedesk.md) reviewed against this machine's menus, item by item.
- [x] Storage mode AHCI, UEFI boot, Fast Boot off. Fast Boot `Disable`, firmware mode UEFI. The boot disk is NVMe and no SATA device is fitted, so the AHCI item does not apply to it.
- [x] Extended idle power states disabled, runtime power management disabled. Both read back `Disable` after the 2026-12-18 reboot.
- [ ] Turbo decision made and recorded, with the latency result that justified it.
- [x] Hyper-threading decision made and recorded, and `isolcpus` chosen to match. **No decision to make**: the i5-6500 has no hyper-threading, and the BIOS offers no such item. `isolcpus=2,3 irqaffinity=0,1` therefore isolates two whole physical cores with no siblings left behind.
- [x] SATA and PCIe power management disabled, AMT disabled, fan always on. `SATA Power Management`, `PCI Express Power Management` and `Active Management (AMT)` all read back `Disable`. `Increase Idle Fan Speed(%)` left at 0; this BIOS has no "fan always on" item, and the 65W chassis fan runs continuously anyway.
- [x] "After power loss" behaviour set deliberately. `Power Off` — Jacob's decision on 2026-12-18. The PC does not come back by itself after a shop power cut, so nothing is live until someone presses the button.
- [x] Any setting this machine does not offer noted in [bios-elitedesk.md](bios-elitedesk.md). Four suggestions have no counterpart in N21 02.63: C-state control, SpeedStep/EIST, hyper-threading and "fan always on". Secure Boot is left enabled; `mokutil --sb-state` confirms it.

## Operating system

- [ ] Debian 13 trixie installed from a verified image; the image checksum and signature were checked. Point release: _______
- [x] Xfce and LightDM, not GNOME. `lightdm.service` enabled and running.
- [x] Hostname set to something that cannot be confused with the lathe. `MillingMachine`.
- [x] All four Debian components present on every Debian source, in `sources.list` or `debian.sources`: `main contrib non-free non-free-firmware`. Corrected on 2026-12-18; as installed, the sources were missing components.
- [ ] `apt-get check` clean and `dpkg --audit` silent.
- [ ] `linux-image-rt-amd64` installed as a metapackage; `uname -a` shows `rt-amd64` and `SMP PREEMPT_RT`. Kernel version: **6.12.122+deb13-rt-amd64**. Metapackage installed 2026-12-18, and the signed image `linux-image-6.12.122+deb13-rt-amd64` came with it, so Secure Boot can stay on. **`uname` not yet confirmed — awaiting the reboot.**
- [x] Kernel update policy decided: tracking or held. **Tracking**, via the `linux-image-rt-amd64` metapackage and no hold. The lathe's accidental freeze is not inherited. Revisit and `apt-mark hold` only once the mill is qualified, and write the reason down then.

## LinuxCNC

- [ ] Signing key fingerprint verified as `0CE3 E444 25B1 1F87 1BBC C6F5 E43B 5A8E 78CC 2927` (the 2025 key; the 2008 bookworm key does not verify trixie).
- [ ] Apt pin on 1:2.9.10 in place, so an older or newer release cannot be installed by accident.
- [ ] `dpkg-query` reports `install ok installed 1:2.9.10` for `linuxcnc-uspace`.
- [ ] `linuxcnc-uspace-dev` 1:2.9.10 installed, and `halcompile` works.
- [ ] `import linuxcnc, hal` succeeds on `/usr/bin/python3` and both come from `/usr/lib/python3/dist-packages`.
- [ ] Package SHA-256 recorded if it was installed from [the local copies](linuxcnc-2.9.10/README.md).
- [ ] No extra apt sources beyond Debian and LinuxCNC trixie, and no Bookworm source, package or preference applied.
- [ ] Simulated install reviewed: all three LinuxCNC candidates from `trixie`, no unexplained removals or downgrades.

## Real-time

- [ ] Boot arguments set, and `/proc/cmdline` compared against `/etc/default/grub` after `update-grub` and a reboot. Set to `quiet isolcpus=2,3 irqaffinity=0,1 intel_idle.max_cstate=2 processor.max_cstate=2`; `update-grub` run and the generated default entry checked by eye in `grub.cfg`. **The `/proc/cmdline` comparison still needs doing after the reboot** — which is the whole point of the item.
- [x] `isolcpus` and `irqaffinity` match the core topology, including sibling pairs if hyper-threading is on. `isolcpus=2,3 irqaffinity=0,1` on a 4-core, 4-thread i5-6500. No hyper-threading, so no sibling pairs to keep together: cores 2 and 3 are isolated whole.
- [x] `irqbalance` absent. Not installed, and nothing is to install it.
- [x] Baseline `latency-test` recorded **before** tuning: **`cyclictest` max 260 µs, avg 2 µs**, stock kernel, idle, no boot arguments — [records/latency-baseline-2026-12-18.md](records/latency-baseline-2026-12-18.md). `latency-test` itself was unavailable (it ships with LinuxCNC, step 7); read the caveats in that record before quoting the figure.
- [ ] Tuning service installed from `/usr/local/sbin`, enabled, and `systemctl status` clean after a reboot.
- [ ] Governor `performance` on every core.
- [ ] Idle states: POLL everywhere, C1 on housekeeping cores only, nothing deeper.
- [ ] Frequency pin decision recorded, with the throttle counts that justified it.
- [ ] `pfifo_fast` on the motion port.
- [ ] Motion-port receive thread found and running at FIFO 70; driver name recorded.
- [ ] Loaded `latency-test`, at least 30 minutes, recorded **after** tuning: _______
- [ ] Thermal throttle counters after boot: **0 on all four cores, package and core, after the stock-kernel baseline** — [records/throttle-2026-12-18.txt](records/throttle-2026-12-18.txt). Idle, with turbo on. Re-read after the loaded run before calling the turbo decision.
- [ ] Servo thread typical and tmax recorded once a configuration runs: _______ (lathe: 91 µs / 150 µs at a 2 ms period)

## Network

- [ ] Motion port and shop port identified physically and labelled.
- [ ] Motion profile: manual `192.168.1.1/24`, no gateway, no DNS, IPv6 ignored, autoconnect on.
- [ ] Shop port on its own subnet; no route or bridge between the two.
- [ ] 7I95T address jumpers W5 and W6 recorded, and the expected address with them.
- [ ] Link comes up on the motion port. Talking to the board stays gated by the [firmware gates](../../docs/hardware/firmware.md).

## Peripherals

- [ ] `solaar show` lists the receiver, keyboard and mouse; models, firmware and battery recorded.
- [ ] Receiver on a USB 2.0 port or an extension away from the cabinet.
- [ ] A wired keyboard is kept with the machine.
- [ ] F-key, scroll and pointer-acceleration settings applied.
- [ ] Reset workaround installed only if the symptom was reproduced; noted either way.
- [ ] `/sys/class/drm` shows real connectors and `xrandr` lists modes.
- [ ] Display at 1920 × 1080, 96 DPI; both project fonts installed.
- [ ] Screen blanking, screensaver and suspend disabled.
- [ ] Touch panel, if fitted, mapped to the correct output.

## Mill software

- [ ] Repository cloned on the machine, with the commit recorded.
- [ ] `which -a python3` puts `/usr/bin/python3` first. No Conda, no Miniforge.
- [ ] No `~/.local` Python packages and no `--break-system-packages` installs.
- [ ] `.venv-mill` built by `tools/setup_mill_venv.sh`; setup exit code recorded.
- [ ] `check_mill_runtime.py` exits zero; its report kept. Exit code recorded separately from setup's.
- [ ] `pip check` clean inside the environment.
- [ ] `.venv-mill-test` built and checked with `--test`.
- [x] `/usr/bin/python3` is 3.13.x: **3.13.5**
- [ ] GUI launches and restores on the 15.6-inch 1920 × 1080 screen at 96 logical DPI without manual resizing.
- [ ] Latency and GUI poll age compared at idle and with CAM loaded, under the intended worker limits: _______
- [ ] NumPy and PyQtGraph resolve from the environment at the versions in `runtime/requirements-mill.txt`; PyQt5 5.15.x from Debian: _______

## Hygiene

- [x] Time synchronisation running and the timezone correct. `America/Los_Angeles`, NTP active, clock synchronised.
- [x] `unattended-upgrades` not installed. Confirmed absent — an unattended kernel or LinuxCNC change on a machine controller is exactly what this guards against.
- [ ] SSH reachable on the shop network only.
- [ ] Power-loss behaviour matches what the BIOS was set to.

## Close out

- [ ] `commissioning/pc/files/check-pc-setup.sh` passes with no FAIL; every WARN explained.
- [ ] Full disk image taken and stored, with its date and the commit of this folder.
- [ ] `apt-mark showmanual` saved for comparison.
- [ ] This folder corrected wherever the EliteDesk disagreed with it.
- [ ] Dated entry added to [agent-sync/HANDOFF.md](../../agent-sync/HANDOFF.md) with the latency results and the applied BIOS settings.
