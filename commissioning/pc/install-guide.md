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
| Debian 13 trixie netinst, amd64, current point release | The mill is built on trixie and its `/usr/bin/python3` 3.13 |
| A second USB stick or a wired network | Firmware and extra packages |
| This repository, cloned or on a stick | The pinned LinuxCNC packages, tuning files and the checker live here |

Download the installer from
`https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/`, then verify it
against the published `SHA256SUMS` and that file's signature before writing it.
Any current 13.x point release is equivalent for this purpose. Record the point
release you used. The earlier guest trials used Debian 12 and do not carry over.

The [LinuxCNC Trixie PREEMPT_RT image](https://linuxcnc.org/downloads/) is an
alternative. It may predate 2.9.10, so check the kernel, the apt sources and the
installed LinuxCNC version against this guide before adding anything, and skip
steps the image already satisfies.

Otherwise use the plain netinst image rather than a live image, and take the "non-free
firmware" variant so the installer can load Realtek or Intel network firmware if
the EliteDesk needs it.

## 2. BIOS

Apply [bios-elitedesk.md](bios-elitedesk.md) before installing, so the installer
sees the final disk mode and boot path. The settings that matter most for the
machine's behaviour later are the idle-state and turbo items; the ones that matter
for getting Debian installed at all are the storage mode and the boot mode.

**Check.** The EliteDesk boots the USB stick in UEFI mode and the installer sees
the internal disk.

## 3. Install Debian 13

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
trixie.

## 4. Base system

Confirm the Debian sources carry all components, matching the lathe. A Debian 13
install may write them to `/etc/apt/sources.list` or in the newer format to
`/etc/apt/sources.list.d/debian.sources`, so read both:

~~~sh
grep -rhv '^#' /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null
~~~

Every Debian entry should carry `main contrib non-free non-free-firmware`
(`Components:` in the newer format). Then:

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

**Check.** `uname -a` shows `rt-amd64` and `SMP PREEMPT_RT`. Record the kernel
version. Debian 13's is from the 6.12 series; the lathe runs 6.1.0-30-rt-amd64,
so its latency figures are a reference, not a target the new kernel must match.

## 6. Boot arguments

See [rt-tuning.md](rt-tuning.md) for how to choose the values for this specific
CPU — the lathe's `isolcpus=2,3` is correct for a four-core N150 and wrong for a
six or eight core EliteDesk.

**On the mill PC as built, the lathe's values are correct unchanged.** Its
i5-6500 is four cores with no hyper-threading, the same shape as the lathe's
N150, so the arguments applied on 2026-12-18 are:

    quiet isolcpus=2,3 irqaffinity=0,1 intel_idle.max_cstate=2 processor.max_cstate=2

Do not read that as permission to copy the lathe's line onto the next EliteDesk.
It is right here because `lscpu --extended` was checked and showed four cores,
four CPUs, CPU *n* on CORE *n*. Check it again on any other machine.

Edit `/etc/default/grub`, then:

~~~sh
sudo update-grub && sudo reboot
cat /proc/cmdline
~~~

**Check.** `/proc/cmdline` contains every token you put in `/etc/default/grub`.
Compare the two by eye every time; a `GRUB_CMDLINE_LINUX_DEFAULT` edit that was
never followed by `update-grub` looks exactly like a working configuration until
you read `/proc/cmdline`.

## 7. LinuxCNC 2.9.10

The mill runs LinuxCNC 2.9.10 from the upstream `trixie` repository. Its
`linuxcnc` and `hal` Python modules are built for Debian 13's Python 3.13 (the
package declares `python3 (>= 3.13~), python3 (<< 3.14)`). The repository also
serves 2.9.5 through 2.9.9, and will serve later releases, so pin first, then
install.

The `trixie` repository is signed with a newer key than the `bookworm` one. The
2008 "EMC Archive Signing Key" that the lathe uses **does not verify it**, so apt
fails with "NO_PUBKEY E43B5A8E78CC2927" if only the old key is installed.

~~~sh
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 commissioning/pc/files/linuxcnc-archive-2025.gpg \
    /etc/apt/keyrings/linuxcnc-archive-2025.gpg
sudo install -m 0644 commissioning/pc/files/linuxcnc-uspace.list \
    /etc/apt/sources.list.d/linuxcnc-uspace.list
sudo install -m 0644 commissioning/pc/files/00-linuxcnc-pin.pref \
    /etc/apt/preferences.d/00-linuxcnc-pin.pref
sudo apt update
apt-cache policy linuxcnc-uspace linuxcnc-uspace-dev linuxcnc-doc-en
apt-get -s install linuxcnc-uspace=1:2.9.10 linuxcnc-uspace-dev=1:2.9.10 \
    linuxcnc-doc-en=1:2.9.10
~~~

Review the simulated transaction first. All three candidates should come from
`www.linuxcnc.org trixie`, and any removal or downgrade needs an explanation before
you go on. Then install:

~~~sh
sudo apt install -y linuxcnc-uspace=1:2.9.10 linuxcnc-uspace-dev=1:2.9.10 \
    linuxcnc-doc-en=1:2.9.10
~~~

Verify the signing key before trusting it. It should be
`0CE3 E444 25B1 1F87 1BBC  C6F5 E43B 5A8E 78CC 2927`, "LinuxCNC Archive Signing
Key", created 2025-10-16:

~~~sh
gpg --show-keys --with-fingerprint /etc/apt/keyrings/linuxcnc-archive-2025.gpg
~~~

The copy in this folder was fetched from `keyserver.ubuntu.com`, the source the
upstream [install script](https://www.linuxcnc.org/linuxcnc-install.sh) uses, and
checked against the signature on the `trixie` release file on 17 December 2026.

If the network is unavailable, or apt rejects the key, install from the copies held
in this repository instead. See [linuxcnc-2.9.10/README.md](linuxcnc-2.9.10/README.md).
Those two files carry the SHA-256 digests published in the signed upstream index.

Do not add the lathe's extra sources. Its stale `buster` LinuxCNC line, QtPyVCP,
mesact, Chrome, VS Code and openSUSE EtherLab repositories are not part of this
build.

**Check.**

~~~sh
dpkg-query -W -f='${Status} ${Version}\n' linuxcnc-uspace
/usr/bin/python3 -c 'import linuxcnc, hal; print(linuxcnc.version)'
~~~

The first must print `install ok installed 1:2.9.10`; a package that is unpacked,
half-configured or awaiting reinstall is not an installation. The second must
import both modules from `/usr/lib/python3/dist-packages`.

## 8. Mesa tools

~~~sh
sudo apt install -y mesaflash
~~~

`mesaflash` comes from Debian (3.4.9-1 on the lathe; record the Debian 13
version) and is enough to identify and flash the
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

> **The mill PC as built has only one wired port.** The EliteDesk 800 G2 DM has a
> single on-board NIC — `eno1`, an Intel I219-LM — plus Wi-Fi (`wlp1s0`, Intel
> Wireless 8260). This section assumes two wired ports and that assumption is
> wrong on this machine. `eno1` is the **motion port**: it is the one with a
> driver worth trusting for a 1 kHz deadline, and the shop side is the side that
> can tolerate Wi-Fi. So either leave the shop network on `wlp1s0`, or add a USB
> or M.2 Ethernet adapter **for the shop port only** — never for motion. Below,
> read "the second port" as "the shop interface, wired or not".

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

Watch for a leftover auto-generated profile on the motion port. On the mill PC,
NetworkManager had already made a `Wired connection 1` bound to `eno1` with
`ipv4.method auto` and autoconnect on, which would race the motion profile the
moment a cable went in. It sits at `connection.autoconnect-priority -999`, below
the new profile's 0, and it is not persisted to
`/etc/NetworkManager/system-connections/`, so it loses and does not survive a
reboot — but check rather than assume:

~~~sh
nmcli -t -f NAME,DEVICE,AUTOCONNECT,AUTOCONNECT-PRIORITY con show
~~~

No gateway and no DNS on this profile. IPv6 is ignored. The second port stays on
DHCP for the shop network. On the mill PC that is `wlp1s0`; with one wired port
the separation the opening paragraph asks for is between `eno1` and the wireless
interface, which still means no bridge and no route between the two.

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
  here for log collection. Keep it on the shop network port only *if the site has a
  separate shop network*. On a site with one flat LAN there is nothing to restrict
  to, and the default all-interfaces bind is correct: the motion port is a
  point-to-point link to the Mesa card, which never initiates TCP, and an idle
  listening socket costs the real-time path nothing. What matters instead is that
  the router does not forward port 22 from the internet. Note that selecting
  `task-ssh-server` during the Debian install already installs and enables it, so
  check before concluding it is absent.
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

The conversational CAM application runs in its own environment and does not need
the LinuxCNC bindings. Qualify it separately.

**Check.** `check_mill_runtime.py` exits zero, reporting Python 3.13, LinuxCNC
2.9.10 bindings, Debian's PyQt5 5.15, and the NumPy and PyQtGraph versions pinned in
[requirements-mill.txt](../../runtime/requirements-mill.txt). The checker targets
Debian 13, Python 3.13 and LinuxCNC 2.9.10, and prints the exact interpreter, PyQt5
and Qt versions the checklist asks you to record, whether or not it passes. Record its
exit code separately from the setup script's: a failed check can leave a populated
environment behind.

`tools/setup_mill_venv.sh` exits zero. The bare `pip check` above exits 1 on Debian
13, reporting only `apt-listchanges ... requires debconf`, which is a packaging
artefact of `python3-debconf` and not a mill problem; the setup script filters that
one line — and only while `debconf` really imports — and still fails on anything
else. The file is shared verbatim with the mill GUI branch. See
[runtime-deps.md](runtime-deps.md) for why, and do not widen the filter.

## 15. Verify the whole build

~~~sh
commissioning/pc/files/check-pc-setup.sh
~~~

It reads the OS release, kernel, boot arguments, LinuxCNC package state and
version, apt pin, Python interpreter, Qt and font versions, governor, idle states,
network configuration and free space, and reports each as PASS, WARN or FAIL. It
changes nothing.

Also record, as the checklist asks, the GUI's first launch and restore on the
15.6-inch 1920 × 1080 screen at 96 logical DPI, and latency and GUI poll age both
at idle and while CAM is doing heavy work.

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
