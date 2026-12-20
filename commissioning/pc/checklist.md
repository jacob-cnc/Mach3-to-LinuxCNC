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
- [x] Turbo decision made and recorded, with the latency result that justified it. **Turbo stays enabled, no frequency pin.** 31 minutes loaded on the tuned rt kernel gave servo tmax 49.7 µs (2.48 % of a 2 ms period), package 67 °C and **zero** throttle events on all four cores. The EliteDesk does not have the lathe's thermal problem, so the lathe's pin is not inherited — [records/latency-loaded-2026-12-18.md](records/latency-loaded-2026-12-18.md).
- [x] Hyper-threading decision made and recorded, and `isolcpus` chosen to match. **No decision to make**: the i5-6500 has no hyper-threading, and the BIOS offers no such item. `isolcpus=2,3 irqaffinity=0,1` therefore isolates two whole physical cores with no siblings left behind.
- [x] SATA and PCIe power management disabled, AMT disabled, fan always on. `SATA Power Management`, `PCI Express Power Management` and `Active Management (AMT)` all read back `Disable`. `Increase Idle Fan Speed(%)` left at 0; this BIOS has no "fan always on" item, and the 65W chassis fan runs continuously anyway.
- [x] "After power loss" behaviour set deliberately. `Power Off` — Jacob's decision on 2026-12-18. The PC does not come back by itself after a shop power cut, so nothing is live until someone presses the button.
- [x] Any setting this machine does not offer noted in [bios-elitedesk.md](bios-elitedesk.md). Four suggestions have no counterpart in N21 02.63: C-state control, SpeedStep/EIST, hyper-threading and "fan always on". Secure Boot is left enabled; `mokutil --sb-state` confirms it.

## Operating system

- [ ] Debian 13 trixie installed from a verified image; the image checksum and signature were checked. **Point release: 13.8** (`/etc/debian_version`, read 2026-12-18). The point release is recorded; the **image checksum and signature are not**, and cannot be reconstructed after the fact — Jacob installed the OS before this record began, so only he can confirm whether the image was verified. Left unticked for that half alone.
- [x] Xfce and LightDM, not GNOME. `lightdm.service` enabled and running.
- [x] Hostname set to something that cannot be confused with the lathe. `MillingMachine`.
- [x] All four Debian components present on every Debian source, in `sources.list` or `debian.sources`: `main contrib non-free non-free-firmware`. Corrected on 2026-12-18; as installed, the sources were missing components.
- [x] `apt-get check` clean and `dpkg --audit` silent. Both confirmed 2026-12-18 after the LinuxCNC install.
- [x] `linux-image-rt-amd64` installed as a metapackage; `uname -a` shows `rt-amd64` and `SMP PREEMPT_RT`. Kernel version: **6.12.122+deb13-rt-amd64**. Metapackage installed 2026-12-18, and the signed image `linux-image-6.12.122+deb13-rt-amd64` came with it, so Secure Boot can stay on. Confirmed after the reboot: `Linux MillingMachine 6.12.122+deb13-rt-amd64 #1 SMP PREEMPT_RT Debian 6.12.122-1 (2026-12-15) x86_64`.
- [x] Kernel update policy decided: tracking or held. **Tracking**, via the `linux-image-rt-amd64` metapackage and no hold. The lathe's accidental freeze is not inherited. Revisit and `apt-mark hold` only once the mill is qualified, and write the reason down then.

## LinuxCNC

- [x] Signing key fingerprint verified as `0CE3 E444 25B1 1F87 1BBC C6F5 E43B 5A8E 78CC 2927` (the 2025 key; the 2008 bookworm key does not verify trixie). Verified 2026-12-18 with `gpg --show-keys`: `LinuxCNC Archive Signing Key <emcboard@linuxcnc.org>`, created 2025-10-16. `apt update` fetched the trixie release file with no `NO_PUBKEY`.
- [x] Apt pin on 1:2.9.10 in place, so an older or newer release cannot be installed by accident. `apt-cache policy` shows 1:2.9.10 at priority 1001 and 2.9.5–2.9.9 plus Debian's own 2.9.4-2+deb13u1 at 500.
- [x] `dpkg-query` reports `install ok installed 1:2.9.10` for `linuxcnc-uspace`. Same for `linuxcnc-uspace-dev` and `linuxcnc-doc-en`.
- [x] `linuxcnc-uspace-dev` 1:2.9.10 installed, and `halcompile` works (`/usr/bin/halcompile`, exit 0).
- [x] `import linuxcnc, hal` succeeds on `/usr/bin/python3` and both come from `/usr/lib/python3/dist-packages`. `linuxcnc.version` 2.9.10, from `linuxcnc.cpython-313-x86_64-linux-gnu.so` — built for Debian 13's Python 3.13 as the guide requires.
- [x] Package SHA-256 recorded if it was installed from [the local copies](linuxcnc-2.9.10/README.md). **Not applicable** — installed from the network over the verified 2025 key, not from the local copies, so there is no local digest to record. Noted in [records/software-2026-12-18.md](records/software-2026-12-18.md).
- [x] No extra apt sources beyond Debian and LinuxCNC trixie, and no Bookworm source, package or preference applied. Sources listed in [records/software-2026-12-18.md](records/software-2026-12-18.md); the only `bookworm` string anywhere is a comment in `linuxcnc-uspace.list` explaining why the 2008 key does not verify trixie.
- [x] Simulated install reviewed: all three LinuxCNC candidates from `trixie`, no unexplained removals or downgrades. `apt-get -s` reported `0 upgraded, 215 newly installed, 0 to remove and 0 not upgraded`, all three targets at 1:2.9.10 from `Debian:linuxcnc`, and every one of the 215 from Debian trixie or linuxcnc.org.

## Real-time

- [x] Boot arguments set, and `/proc/cmdline` compared against `/etc/default/grub` after `update-grub` and a reboot. Set to `quiet isolcpus=2,3 irqaffinity=0,1 intel_idle.max_cstate=2 processor.max_cstate=2`; `update-grub` run and the generated default entry checked by eye in `grub.cfg`. Compared after the reboot on 2026-12-18: every configured argument is live, nothing missing and nothing extra, and `/sys/devices/system/cpu/isolated` reports `2-3`.
- [x] `isolcpus` and `irqaffinity` match the core topology, including sibling pairs if hyper-threading is on. `isolcpus=2,3 irqaffinity=0,1` on a 4-core, 4-thread i5-6500. No hyper-threading, so no sibling pairs to keep together: cores 2 and 3 are isolated whole.
- [x] `irqbalance` absent. Not installed, and nothing is to install it.
- [x] Baseline `latency-test` recorded **before** tuning: **`cyclictest` max 260 µs, avg 2 µs**, stock kernel, idle, no boot arguments — [records/latency-baseline-2026-12-18.md](records/latency-baseline-2026-12-18.md). `latency-test` itself was unavailable (it ships with LinuxCNC, step 7); read the caveats in that record before quoting the figure.
- [x] Tuning service installed from `/usr/local/sbin`, enabled, and `systemctl status` clean after a reboot. Installed to `/usr/local/sbin/mill-rt-tuning.sh` with `NIC="eno1"`. **Verified across the reboot of 2026-12-18 09:57 PST**: `active (exited)`, `Result=success`, `NRestarts=0`, started 09:57:45 and finished 09:57:46 inside the 9.9 s userspace startup, so it ran from the boot path and not by hand. The journal for the boot shows every action applied — governor `performance`, `POLL C1` on cpu0/1 and `POLL` on the isolated cpu2/3, `pfifo_fast` on `eno1`, and both `irq/124-eno1` and `napi/eno1-8193` raised to FIFO 70. No failed units, system or user, and the throttle counters sum to 0.
- [x] Governor `performance` on every core. All four confirmed.
- [x] Idle states: POLL everywhere, C1 on housekeeping cores only, nothing deeper. cpu0/cpu1 `POLL C1`, cpu2/cpu3 `POLL`.
- [x] Frequency pin decision recorded, with the throttle counts that justified it. **No pin** — `CPU_FREQ_KHZ` left empty in `mill-rt-tuning.sh`; the governor does the work alone. Throttle counts after the loaded run: 0 on every one of the 24 counters (core and package, four cores) — [records/throttle-after-loaded-2026-12-18.txt](records/throttle-after-loaded-2026-12-18.txt).
- [x] `pfifo_fast` on the motion port. `qdisc pfifo_fast 8001: root refcnt 2 bands 3` on `eno1`, replacing Debian's `fq_codel`.
- [x] Motion-port receive thread found and running at FIFO 70; driver name recorded. Driver **`e1000e`**. **Two** threads found and both raised: the threaded IRQ `irq/124-eno1` that PREEMPT_RT creates for an Intel port, and `napi/eno1-8193` from enabling threaded NAPI. The guide expected the Intel case to use the IRQ thread alone; on this machine both exist and the script raises both, so the Realtek-specific concern does not arise.
- [x] Loaded `latency-test`, at least 30 minutes, recorded **after** tuning: **servo tmax 49.7 µs at a 2 ms period (2.48 % of period), 31 min 36 s under load average ~7.8, package 56→67 °C, 0 throttle events.** Max reached at 151 s then flat for 29 minutes. Lathe comparison: 150 µs / 7.5 %. Two gaps recorded in [records/latency-loaded-2026-12-18.md](records/latency-loaded-2026-12-18.md) — no motion-port traffic (card not cabled) and no "typical" figure (`sj` is a cumulative max).
- [x] Thermal throttle counters after boot: **0 on all four cores, package and core, after the stock-kernel baseline** — [records/throttle-2026-12-18.txt](records/throttle-2026-12-18.txt). Idle, with turbo on. Re-read after the loaded run before calling the turbo decision. **Re-read after the 31-minute loaded run on the tuned rt kernel: still 0 on all 24 counters** — [records/throttle-after-loaded-2026-12-18.txt](records/throttle-after-loaded-2026-12-18.txt). That is what settled the turbo decision.
- [ ] Servo thread typical and tmax recorded once a configuration runs: **tmax 49.7 µs from `latency-test`; typical not yet captured** (lathe: 91 µs / 150 µs at a 2 ms period). Still open deliberately: this item wants the figures from a running configuration, and `latency-test` is not one. The `sj` signal is a cumulative maximum, so sampling it cannot produce a typical value — use the `latency-test` window or `latency-histogram`.

## Network

- [ ] Motion port and shop port identified physically and labelled.
- [x] Motion profile: manual `192.168.1.1/24`, no gateway, no DNS, IPv6 ignored, autoconnect on. Created as `MESA 7I95T` on `eno1` and persisted to `/etc/NetworkManager/system-connections/`. Not yet active — `eno1` has no carrier until the card is cabled.
- [x] Shop port on its own subnet; no route or bridge between the two. Shop is Wi-Fi `wlp1s0` on 192.168.0.0/24 holding the only default route; `eno1` has no gateway and no route; no bridge devices exist.
- [ ] 7I95T address jumpers W5 and W6 recorded, and the expected address with them.
- [ ] Link comes up on the motion port. Talking to the board stays gated by the [firmware gates](../../docs/hardware/firmware.md).

## Peripherals

- [x] `solaar show` lists the receiver, keyboard and mouse; models, firmware and battery recorded in [records/peripherals-2026-12-18.md](records/peripherals-2026-12-18.md).
- [ ] Receiver on a USB 2.0 port or an extension away from the cabinet.
- [ ] A wired keyboard is kept with the machine.
- [x] F-key, scroll and pointer-acceleration settings applied. Fn lock set so F1–F12 need no modifier (matters: Axis binds F1 to E-stop); pointer set to the flat profile and made persistent in `/etc/X11/xorg.conf.d/90-mill-pointer.conf`. Scroll ratchet/smart-shift do not exist on the M575S — see the record.
- [x] Reset workaround installed only if the symptom was reproduced; noted either way. **Not installed — symptom not reproduced.** Recorded in [records/peripherals-2026-12-18.md](records/peripherals-2026-12-18.md).
- [x] `/sys/class/drm` shows real connectors and `xrandr` lists modes. `card0-DP-1` connected; modes listed.
- [ ] Display at 1920 × 1080, 96 DPI; both project fonts installed. Fonts done (`fonts-jetbrains-mono` 2.304+ds-5, `fonts-inter` 4.1+ds-1). **The panel attached on 2026-12-18 is a temporary monitor, not the machine's 15.6-inch screen** — 409 × 230 mm, about 18.5 in and ~119 DPI. This cannot be signed off until the real panel is fitted.
- [x] Screen blanking, screensaver and suspend disabled. Xfce power-manager keys set (`dpms-enabled=false`, `blank-on-ac=0`, `dpms-on-ac-sleep/off=0`, `inactivity-on-ac=0`); `xset q` now reports timeout 0 and DPMS disabled; `light-locker` autostart suppressed; `sleep.target`, `suspend.target`, `hibernate.target` and `hybrid-sleep.target` masked. As found it blanked at 10 min and powered the display off at 15.
- [ ] Touch panel, if fitted, mapped to the correct output.

## Mill software

- [x] Repository cloned on the machine, with the commit recorded. `/home/jacob/Mach3-to-LinuxCNC`, branch `claude/mill-pc-commissioning`; commit recorded in [records/software-2026-12-18.md](records/software-2026-12-18.md).
- [x] `which -a python3` puts `/usr/bin/python3` first. No Conda, no Miniforge. Confirmed: `/usr/bin/python3` then `/bin/python3`, and no conda/miniforge directory anywhere.
- [x] No `~/.local` Python packages and no `--break-system-packages` installs. `~/.local/lib/python*/site-packages` is empty.
- [x] `.venv-mill` built by `tools/setup_mill_venv.sh`; setup exit code recorded. **Setup exit code 0** as of 2026-12-18, after the `pip check` step was taught to filter the one Debian false positive — see the `pip check` item below. It exited 1 when first built, from that step alone; the environment itself built correctly both times.
- [x] `check_mill_runtime.py` exits zero; its report kept. Exit code recorded separately from setup's. **Checker exit code 0** (setup's was 1). Reports python 3.13.5 on Debian 13, PyQt5 5.15.11 / Qt 5.15.15, bindings from `/usr/lib/python3/dist-packages`, numpy and pyqtgraph from `.venv-mill`.
- [x] `pip check` clean inside the environment, apart from one documented Debian 13 false positive. Raw `pip check` reports exactly `apt-listchanges 4.8 requires debconf, which is not installed` and nothing else: `debconf.py` is present and imports, but `python3-debconf` ships no `dist-info`, so pip cannot see it as a distribution while `apt-listchanges` declares `Requires-Dist: debconf`. It reproduces on the system interpreter, so it is unrelated to the mill environment and to `--system-site-packages`. **Resolved 2026-12-18 by Jacob's decision**: `setup_mill_venv.sh` filters that single line, anchored at both ends and not pinned to apt-listchanges' version, **and only while `import debconf` really works**; any other complaint still exits 1. The check is narrowed, not disabled. The file is the union of commissioning `9388529` and mill GUI `5bcc5b6`, settled on the GUI branch as `03b6c26` and taken here **verbatim** so the branches cannot drift. Tested on this PC against six cases — clean check, false positive alone, future apt-listchanges version, false positive alongside a real breakage, a different package wanting `debconf`, and `debconf` genuinely missing — the first three pass, the last three exit 1. Both environments rebuilt with it: exit 0. A bare `pip check` run by hand still exits 1.
- [x] Mill GUI and Conversational Mill both deployed and exercised on this PC (2026-12-18). GUI at `~/mill-gui` (`claude/mill-gui-foundation` `5bcc5b6`); CAM at `~/Conversational-Mill` (`claude/project-thread-yn7n9i` `980f02a`) installed per-user to `~/.local/bin/convmill`. `tools/mill_pc_gui_check.sh` **all four steps PASS** (runtime, offline GUI, 144 targeted tests, SIM profile in LinuxCNC 2.9.10); CAM's own suite **71 passed, 1 skipped**; `convmill doctor` green apart from the optional C++ adaptive core. **The live link works**: GUI showed `LINK OK`, CAM showed `mill connected` with the controller's tool table live. Simulation only — no Mesa, no firmware, no motion, `config/live` untouched. Caveats and four defects found are in [records/gui-cam-deployment-2026-12-18.md](records/gui-cam-deployment-2026-12-18.md).
- [x] `.venv-mill-test` built and checked with `--test`. Checker exit 0; pytest 9.2.0 and pytest-qt 4.5.0 as pinned. **Setup exit 0** since 2026-12-18; it exited 1 before that from the same `pip check` false positive.
- [x] `/usr/bin/python3` is 3.13.x: **3.13.5**
- [ ] GUI launches and restores on the 15.6-inch 1920 × 1080 screen at 96 logical DPI without manual resizing. **Launched successfully on 2026-12-18, but on the temporary 18.5-inch monitor, so this cannot be signed off.** The GUI was deployed to `~/mill-gui` (worktree, `claude/mill-gui-foundation` at `5bcc5b6`) and started by LinuxCNC through `config/sim/display.sh`: window "Industry Mill 3040 — SIM" at **1920 × 1080 with no manual resizing**, all eight tabs drawn. **Restore across a close/reopen cycle was not exercised.** Redo both halves on the real panel. See [records/gui-cam-deployment-2026-12-18.md](records/gui-cam-deployment-2026-12-18.md).
- [ ] Latency and GUI poll age compared at idle and with CAM loaded, under the intended worker limits: _______ **Not measured.** Both applications now run on this PC and the live link between them works, so the comparison is possible, but no latency or poll-age figures were taken with CAM loaded on 2026-12-18. Still open.
- [x] NumPy and PyQtGraph resolve from the environment at the versions in `runtime/requirements-mill.txt`; PyQt5 5.15.x from Debian: **numpy 2.4.5 and pyqtgraph 0.14.0 from `.venv-mill`, PyQt5 5.15.11 with Qt 5.15.15 from Debian.**

## Hygiene

- [x] Time synchronisation running and the timezone correct. `America/Los_Angeles`, NTP active, clock synchronised.
- [x] `unattended-upgrades` not installed. Confirmed absent — an unattended kernel or LinuxCNC change on a machine controller is exactly what this guards against.
- [x] SSH reachable on the shop network only. **The earlier entry here was wrong and is corrected: `openssh-server` was installed and listening all along.** It arrived twice — `task-ssh-server` at Debian install time (2026-12-17 23:44, automatic) and again explicitly in the tools batch at 2026-12-18 00:21, which marked it manual. `ssh.service` is enabled and active, `sshd` 10.0p1 listening on `0.0.0.0:22` and `[::]:22`, password authentication on, `permitrootlogin without-password`, no firewall (no nftables rules, no ufw). Verified 2026-12-18 by `ss -tlnp` and by reading the banner off port 22.
- [x] … and **"shop network only" is moot on this site**, which is why the item kept resisting a method. Jacob has **one flat Wi-Fi LAN** shared by the shop and the house (`wlp1s0`, 192.168.0.185/24, gateway 192.168.0.1) — there is no separate shop network to restrict to. The item as written assumed the lathe's two-network layout. `0.0.0.0` does include the motion port, but `eno1` is a point-to-point link to the 7I95T, which never initiates TCP, so nothing can reach port 22 there; a listening socket also generates no traffic, so the real-time path is unaffected. **The one thing that would change this: do not add a port-22 forward on the router** — that, not the bind address, is what would expose it beyond the LAN. Not verified from here, since it is a router setting.
- [x] … and **reachability confirmed from a real client**: Jacob logged in from his Windows development machine on 2026-12-18 at 10:35 PST — `Accepted password for jacob from 192.168.0.145 port 52950 ssh2` in the `ssh` journal. Remote access over the flat Wi-Fi LAN is proven end to end, not just listening.
- [ ] Power-loss behaviour matches what the BIOS was set to. BIOS "After Power Loss" is **Power Off** (Jacob's deliberate decision, 2026-12-18). Verifying it needs an actual power cut, so this is a physical test for Jacob.

## Close out

- [x] `commissioning/pc/files/check-pc-setup.sh` passes with no FAIL; every WARN explained. **36 PASS, 0 WARN, 0 FAIL** on 2026-12-18 with `MESA_NIC=eno1`, so there are no WARNs left to explain. It was 19/7/5 at the start of the session.
- [ ] Full disk image taken and stored, with its date and the commit of this folder.
- [x] `apt-mark showmanual` saved for comparison. 240 packages in [records/apt-manual-2026-12-18.txt](records/apt-manual-2026-12-18.txt).
- [x] This folder corrected wherever the EliteDesk disagreed with it. 2026-12-18: one NIC not two, the four-core split, four absent BIOS items, no Bluetooth radio at all, a temporary monitor rather than the 15.6-inch panel, e1000e having both a threaded IRQ and threaded NAPI, NetworkManager's leftover DHCP profile on the motion port, `python3-pyqt5` arriving as a LinuxCNC dependency, and `pip check` being unable to pass on Debian 13.
- [x] Dated entry added to [agent-sync/HANDOFF.md](../../agent-sync/HANDOFF.md) with the latency results and the applied BIOS settings. Entry `2026-12-18 (late)`.
