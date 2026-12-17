# PC commissioning checklist

Sign-off for the mill controller PC. Tick an item only when it has been checked on
the mill PC itself, and record the value next to it where the item asks for one.
Nothing here releases machine motion; the [machine checklist](../README.md)
governs that.

## Record

- [ ] EliteDesk model, product number and serial recorded.
- [ ] BIOS version and date recorded, before and after any update.
- [ ] CPU model, physical cores and hyper-threading state recorded from `lscpu --extended`.
- [ ] Memory, disk model and capacity recorded.
- [ ] Every network interface recorded with its name, MAC and controller from `lspci` and `ip -br link`.
- [ ] Graphics controller recorded from `lspci`.
- [ ] BIOS pages photographed after the settings were applied.

## BIOS

- [ ] [Suggested settings](bios-elitedesk.md) reviewed against this machine's menus, item by item.
- [ ] Storage mode AHCI, UEFI boot, Fast Boot off.
- [ ] Extended idle power states disabled, runtime power management disabled.
- [ ] Turbo decision made and recorded, with the latency result that justified it.
- [ ] Hyper-threading decision made and recorded, and `isolcpus` chosen to match.
- [ ] SATA and PCIe power management disabled, AMT disabled, fan always on.
- [ ] "After power loss" behaviour set deliberately.
- [ ] Any setting this machine does not offer noted in [bios-elitedesk.md](bios-elitedesk.md).

## Operating system

- [ ] Debian 13 Trixie installed from a verified image; the image checksum and signature were checked.
- [ ] Xfce and LightDM, not GNOME.
- [ ] Hostname set to something that cannot be confused with the lathe.
- [ ] Debian sources checked for Trixie and required firmware components.
- [ ] `apt-get check` clean and `dpkg --audit` silent.
- [ ] `linux-image-rt-amd64` installed as a metapackage; `uname -a` shows `rt-amd64` and `SMP PREEMPT_RT`.
- [ ] Kernel update policy decided: tracking or held. If held, `apt-mark hold` applied and the reason written down.

## LinuxCNC

- [ ] Signed Trixie sources verified. Record the installed versions and package provenance per [runtime dependencies](runtime-deps.md).
- [ ] linuxcnc-uspace, linuxcnc-uspace-dev and linuxcnc-doc-en configured at 1:2.9.10. Verify halcompile availability.
- [ ] Debian /usr/bin/python3 is 3.13 and imports the matching linuxcnc and hal modules. Record paths.
- [ ] Confirm no old Bookworm source, package or preference was applied.

## Real-time

- [ ] Boot arguments set, and `/proc/cmdline` compared against `/etc/default/grub` after `update-grub` and a reboot.
- [ ] `isolcpus` and `irqaffinity` match the core topology, including sibling pairs if hyper-threading is on.
- [ ] `irqbalance` absent.
- [ ] Baseline `latency-test` recorded **before** tuning: _______
- [ ] Tuning service installed from `/usr/local/sbin`, enabled, and `systemctl status` clean after a reboot.
- [ ] Governor `performance` on every core.
- [ ] Idle states: POLL everywhere, C1 on housekeeping cores only, nothing deeper.
- [ ] Frequency pin decision recorded, with the throttle counts that justified it.
- [ ] `pfifo_fast` on the motion port.
- [ ] Motion-port receive thread found and running at FIFO 70; driver name recorded.
- [ ] Loaded `latency-test`, at least 30 minutes, recorded **after** tuning: _______
- [ ] Thermal throttle counters after boot: _______ (lathe: 0)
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
- [ ] Separate runtime and test environments verified on Python 3.13. Record Debian PyQt5 and Qt versions, dependency resolution and pip check results.
- [ ] Updated Trixie runtime and test checks pass. Preserve logs separately from historical trials.
- [ ] Verify launch and restore at 15.6 inches, 1920 x 1080 and 96 logical DPI without manual resizing.
- [ ] Compare idle and CAM-loaded latency and GUI poll age under the intended worker limits.

## Hygiene

- [ ] Time synchronisation running and the timezone correct.
- [ ] `unattended-upgrades` not installed.
- [ ] SSH reachable on the shop network only.
- [ ] Power-loss behaviour matches what the BIOS was set to.

## Close out

- [ ] `Trixie-qualified PC checker` passes with no FAIL; every WARN explained.
- [ ] Full disk image taken and stored, with its date and the commit of this folder.
- [ ] `apt-mark showmanual` saved for comparison.
- [ ] This folder corrected wherever the EliteDesk disagreed with it.
- [ ] Dated entry added to [agent-sync/HANDOFF.md](../../agent-sync/HANDOFF.md) with the latency results and the applied BIOS settings.
