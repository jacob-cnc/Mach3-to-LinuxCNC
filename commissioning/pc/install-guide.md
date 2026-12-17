# Mill PC installation guide

Bare HP EliteDesk to a qualified LinuxCNC controller. Work through the sections in
order; each one ends with a check you can run before moving on. Record the result
of every check in the [PC checklist](checklist.md).

Scope: the computer only. No part of this guide connects to the mill, flashes the
7I95T or enables motion. The [firmware gates](../../docs/hardware/firmware.md) and
the [machine checklist](../README.md) control all of that, and physical startup
remains inhibited.

**Before you start, record the as-found state.** Note the EliteDesk model and
product number, BIOS version and date, CPU, memory, disks and every network
interface, and photograph the BIOS pages you change. The survey discipline that
applies to the mill applies to its controller.

## 1. Media and groundwork

| Item | Why |
| --- | --- |
| Debian 12 bookworm netinst, amd64, current point release | The whole project is pinned to bookworm and to `/usr/bin/python3` 3.11.2 |
| A second USB stick or a wired network | Firmware and extra packages |
| This repository, cloned or on a stick | The pinned LinuxCNC packages, tuning files and the checker live here |

Download the installer from
`https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/`, then verify it
against the published `SHA256SUMS` and that file's signature before writing it.
The project's isolated guest trials used Debian 12.15; any current 12.x point
release is equivalent for this purpose.

Use the plain netinst image rather than a live image, and take the "non-free
firmware" variant so the installer can load Realtek or Intel network firmware if
the EliteDesk needs it.

## 2. BIOS

Apply [bios-elitedesk.md](bios-elitedesk.md) before installing, so the installer
sees the final disk mode and boot path. The settings that matter most for the
machine's behaviour later are the idle-state and turbo items; the ones that matter
for getting Debian installed at all are the storage mode and the boot mode.

**Check.** The EliteDesk boots the USB stick in UEFI mode and the installer sees
the internal disk.

## 3. Install Debian 12

Guided partitioning onto the whole disk is fine. The lathe uses one 512 MB EFI
partition, one ext4 root and a 976 MB swap partition, with 27 GB of 477 GB in use.
Leave swap in place but expect it to stay unused.

At the software selection step choose:

- Debian desktop environment, and **Xfce** under it
- standard system utilities
- SSH server

Do not choose GNOME. The lathe runs Xfce with LightDM, it is light enough to stay
out of the servo thread's way, and the GUI's layout was checked against it.

Set a root password or leave it empty to get `sudo` on the first user, whichever
you prefer; the lathe's first user is in `sudo`, `dialout`, `audio`, `video` and
`adm`.

**Check.** The machine boots to the Xfce desktop and `cat /etc/os-release` reports
bookworm.

## 4. Base system

Confirm the Debian sources carry all components, matching the lathe:

~~~sh
grep -v '^#' /etc/apt/sources.list
~~~

Each `deb` line should end with `main contrib non-free non-free-firmware`. Then:

~~~sh
sudo apt update && sudo apt full-upgrade
sudo apt install -y build-essential dkms git ethtool dmidecode usbutils pciutils \
    evtest mesa-utils gparted synaptic gdebi xclip dos2unix vim-gtk3 geany \
    openssh-server
~~~

Set the hostname to something unambiguous, `mill` rather than `debian`, so the two
machines cannot be confused over SSH.

**Check.** `apt-get check` succeeds and `sudo dpkg --audit` prints nothing.

## 5. Real-time kernel

~~~sh
sudo apt install -y linux-image-rt-amd64 linux-headers-rt-amd64 rt-tests
sudo reboot
~~~

Install the `linux-image-rt-amd64` metapackage, not a single versioned image. The
lathe has only the versioned image, so its kernel can never be updated — a
deliberate freeze is defensible on a qualified machine, but inherit it by choice
and not by accident. If you do decide to freeze, hold the package explicitly with
`apt-mark hold` and write down why.

After the reboot, confirm the real-time kernel is the one running and that it is
the default GRUB entry:

~~~sh
uname -a | grep PREEMPT_RT
~~~

**Check.** `uname -a` shows `rt-amd64` and `SMP PREEMPT_RT`. The lathe runs
6.1.0-30-rt-amd64.

## 6. Boot arguments

See [rt-tuning.md](rt-tuning.md) for how to choose the values for this specific
CPU — the lathe's `isolcpus=2,3` is correct for a four-core N150 and wrong for a
six or eight core EliteDesk. Edit `/etc/default/grub`, then:

~~~sh
sudo update-grub && sudo reboot
cat /proc/cmdline
~~~

**Check.** `/proc/cmdline` contains every token you put in `/etc/default/grub`.
Compare the two by eye every time; a `GRUB_CMDLINE_LINUX_DEFAULT` edit that was
never followed by `update-grub` looks exactly like a working configuration until
you read `/proc/cmdline`.

## 7. LinuxCNC 2.9.6

The project is pinned to LinuxCNC 2.9.6 because the lathe's `linuxcnc` and `hal`
Python modules are built for Debian 12's Python 3.11. The upstream bookworm
repository has since published 2.9.7 through 2.9.10, so an unpinned
`apt install linuxcnc-uspace` gets the wrong version. Pin first, then install.

~~~sh
sudo install -m 0644 commissioning/pc/files/linuxcnc.gpg.key.binary.gpg \
    /etc/apt/trusted.gpg.d/linuxcnc.gpg.key.binary.gpg
sudo install -m 0644 commissioning/pc/files/linuxcnc-uspace.list \
    /etc/apt/sources.list.d/linuxcnc-uspace.list
sudo install -m 0644 commissioning/pc/files/00-linuxcnc-pin.pref \
    /etc/apt/preferences.d/00-linuxcnc-pin.pref
sudo apt update
sudo apt install -y linuxcnc-uspace=1:2.9.6 linuxcnc-uspace-dev=1:2.9.6 \
    linuxcnc-doc-en=1:2.9.6
~~~

Verify the signing key before trusting it. It should be
`EEDD 0D29 F81D CAA0 D258  661F 3CB9 FD14 8F37 4FEF`, "EMC Archive Signing Key":

~~~sh
gpg --show-keys --with-fingerprint /etc/apt/trusted.gpg.d/linuxcnc.gpg.key.binary.gpg
~~~

If the network is unavailable, or apt rejects the key, install from the copies held
in this repository instead — see [linuxcnc-2.9.6/README.md](linuxcnc-2.9.6/README.md).
Those two files carry the SHA-256 digests published in the upstream index.

Do not add the lathe's extra sources. Its stale `buster` LinuxCNC line, QtPyVCP,
mesact, Chrome, VS Code and openSUSE EtherLab repositories are not part of this
build.

**Check.**

~~~sh
dpkg-query -W -f='${Status} ${Version}\n' linuxcnc-uspace
python3 -c 'import linuxcnc, hal; print(linuxcnc.version)'
~~~

The first must print `install ok installed 1:2.9.6`; a package that is unpacked,
half-configured or awaiting reinstall is not an installation. The second must
import both modules from `/usr/lib/python3/dist-packages`.

## 8. Mesa tools

~~~sh
sudo apt install -y mesaflash
~~~

`mesaflash` 3.4.9-1 comes from Debian and is enough to identify and flash the
7I95T. `hostmot2-firmware-*` packages carry images for PCI cards and are not
needed: the 7I95T images this project uses are in
[reference/mesa/7i95t](../../reference/mesa/7i95t), verified against
`reference/mesa/SHA256SUMS`.

`mesact` is on the lathe from a third-party repository. It is a configuration
generator, and the mill config is written by hand in this repository, so leave it
out.

## 9. Network

Give the mill the same arrangement as the lathe: one port for the shop network and
one dedicated to the Mesa card, with no bridge or route between them.

Identify the ports first — unplug one and watch which name loses carrier:

~~~sh
ip -br link
~~~

Then create the motion profile, substituting the real interface name:

~~~sh
sudo nmcli con add type ethernet ifname INTERFACE con-name "MESA 7I95T" \
    ipv4.method manual ipv4.addresses 192.168.1.1/24 \
    ipv6.method ignore connection.autoconnect yes
~~~

No gateway and no DNS on this profile. IPv6 is ignored. The second port stays on
DHCP for the shop network.

Per the [7I95T manual](../../reference/mesa/manuals/7i95tman.pdf), jumpers W5 and
W6 select the address: the fixed default is `192.168.1.121`, while the as-shipped
EEPROM address is `10.10.10.10`. Confirm the jumpers before expecting a reply at
`.121`.

**Check.** `ip -br addr` shows `192.168.1.1/24` on the motion port and the shop
port on its own subnet. Testing against the board itself — `ping 192.168.1.121`
and `mesaflash --device 7I95T --addr 192.168.1.121 --readhmid` — belongs to the
[firmware gates](../../docs/hardware/firmware.md) and needs the card powered. Do
not flash anything as part of PC commissioning.

## 10. Latency

Measure before tuning, so you know what the tuning bought.

~~~sh
latency-test
~~~

Let it run at least 30 minutes while you load the machine: drag windows, scroll a
browser, copy a large file, run `glxgears`, flood the shop network port. The
numbers you want are the maximum jitter figures, not the averages.

`latency-histogram` and `cyclictest` from `rt-tests` give finer detail when a
result needs explaining.

**Check and acceptance.** The lathe's qualified baseline, for reference:

| Measure | Lathe value |
| --- | --- |
| Servo thread period | 2 ms |
| Servo thread typical / tmax | 91 µs / 150 µs |
| Mesa read tmax | 115 µs |

A figure comparable to that, with no outliers beyond about a quarter of the servo
period, is a good PC. Anything that produces occasional spikes of hundreds of
microseconds needs the BIOS re-examined before you accept the machine, because
that is usually firmware taking the CPU away rather than anything Linux is doing.

## 11. Real-time tuning

Apply [rt-tuning.md](rt-tuning.md), which covers the governor, idle states, the
network receive path and the boot-time service. Re-run `latency-test` afterwards
and keep both results.

## 12. Peripherals

Apply [peripherals.md](peripherals.md) for the Logitech keyboard and mouse,
Bluetooth, the display mode and any touch input.

## 13. Shop hygiene

These are not real-time settings, they are the difference between a machine
controller and a desktop.

- **No screen blanking or sleep.** In Xfce, turn off the display power management
  and the screensaver in the power manager, and disable suspend. A controller that
  blanks mid-cycle is a hazard at the machine.
- **Time.** Confirm `systemd-timesyncd` is running and the timezone is right, so
  log timestamps can be compared against the lathe and against this repository.
- **No surprise upgrades.** Do not install `unattended-upgrades`. Updates on a
  qualified machine are a deliberate act, followed by a latency re-check.
- **Remote access.** `openssh-server` is enabled on the lathe and is worth having
  here for log collection. Keep it on the shop network port only.
- **Power loss.** Decide whether the EliteDesk should power on automatically after
  a power cut, and set it deliberately in the BIOS either way.

## 14. Mill software and runtime dependencies

Follow [runtime-deps.md](runtime-deps.md). In short, from a clone of this
repository on the mill PC:

~~~sh
sudo apt install -y fonts-jetbrains-mono fonts-inter
tools/setup_mill_venv.sh
PYTHONNOUSERSITE=1 .venv-mill/bin/python -I tools/check_mill_runtime.py
PYTHONNOUSERSITE=1 .venv-mill/bin/python -I -m pip check
~~~

Do not install anything with `pip --user` and do not add Miniforge or Conda. The
lathe has both, and both are the reason the mill agreement requires virtual
environments.

**Check.** `check_mill_runtime.py` exits zero, reporting Python 3.11.2, LinuxCNC
2.9.6 bindings, Debian PyQt5 5.15.9, NumPy 2.4.5 and PyQtGraph 0.14.0. Record its
exit code separately from the setup script's: a failed check can leave a populated
environment behind.

## 15. Verify the whole build

~~~sh
commissioning/pc/files/check-pc-setup.sh
~~~

It reads the OS release, kernel, boot arguments, LinuxCNC package state and
version, apt pin, Python interpreter, Qt and font versions, governor, idle states,
network configuration and free space, and reports each as PASS, WARN or FAIL. It
changes nothing.

## 16. Image the finished machine

Take a full disk image once the checks pass and before any machine work begins, so
a PC rebuild never becomes a reason to re-derive the tuning. Keep it with the
project's other recovery material and note its date and the commit of this folder
that produced the build.

## 17. Hand off

Add a dated entry to [agent-sync/HANDOFF.md](../../agent-sync/HANDOFF.md) with the
latency results, the BIOS settings as applied, and anything in this folder the
EliteDesk contradicted. The PC is then ready for the parts of the
[machine checklist](../README.md) that need a controller — none of which release
motion.
