# Lathe PC survey

Read-only survey of the working Industry CAM lathe controller on 16 December 2026.
Nothing was installed, started or changed. This is the evidence base for the rest
of this folder. Values are what the lathe does, not what the mill PC must do; the
mill PC is different hardware and some of these settings exist to work around
faults specific to the lathe.

> **This is a record, not a plan, and it is a record of the lathe *before* its own
> migration.** It will be out of date the moment the lathe moves to Debian 13. The
> lathe's migration — what it keeps, what it rebuilds and what blocks it — lives in
> [`docs/migration/` in the Industry CAM Engine repository](https://github.com/jacob-cnc/Industry-CAM-Engine/tree/main/docs/migration). If this page and
> that folder disagree about the lathe, that folder is right.

## Platform

| Item | Observed |
| --- | --- |
| OS | Debian GNU/Linux 12 (bookworm) |
| Kernel | 6.1.0-30-rt-amd64, `6.1.124-1`, SMP PREEMPT_RT |
| Hostname | lathe |
| Desktop | Xfce 4.18 by `task-xfce-desktop` 3.73, LightDM 1.26.0-8 greeter |
| Interpreter | `/usr/bin/python3` 3.11.2 (`python3` 3.11.2-1+b1) |
| LinuxCNC | `linuxcnc-uspace` 1:2.9.6, `linuxcnc-uspace-dev` 1:2.9.6, docs de/en/es/fr 1:2.9.6 |
| Mesa tools | `mesaflash` 3.4.9-1, `mesact` 2.1.8, `hostmot2-firmware-all` 0.8.21.g5be856c |
| Disk | One 477 GB SATA disk: 512 MB EFI, 475 GB root ext4, 976 MB swap. 27 GB used |
| Memory | 15 GiB |

## Processor and thermal behaviour

Intel N150, four cores, no hyper-threading, 700 MHz to 3600 MHz. This is a small
fanless-class part in a mini PC. Two findings drove the tuning:

- Left unpinned, the N150 turbos to 3.6 GHz, reaches about 83 °C and throttles
  continuously. More than 1700 throttle events were logged in two minutes, and the
  resulting clock swings showed up as servo thread jitter. Pinning both the
  minimum and maximum frequency to 2.4 GHz removed it.
- With `intel_idle.max_cstate=1` the N150 exposes only the POLL state, so every
  core spins and the package idles near 72 °C. `intel_idle.max_cstate=2` allows C1
  on the housekeeping cores while the isolated cores keep polling.

After both corrections, the core and package throttle counters read zero and the
package ran at 68 °C one minute after boot. An EliteDesk with a fan and a desktop
part is a different thermal problem; see [rt-tuning.md](rt-tuning.md).

## Boot arguments

`/etc/default/grub` carries:

    GRUB_CMDLINE_LINUX_DEFAULT="quiet isolcpus=2,3 irqaffinity=0,1 intel_idle.max_cstate=2 processor.max_cstate=2"

`/proc/cmdline` matches. `irqbalance` is not running.

## Measured real-time baseline

LinuxCNC idle, after the idle-state correction:

| Measure | Value |
| --- | --- |
| Servo thread period | 2 ms |
| Servo thread typical / tmax | 91 µs / 150 µs, 7.5 % of the period |
| `hm2_7i96s.0.read` tmax | 115 µs, almost all of it the Ethernet round trip |
| Write tmax | 20 µs |
| Motion controller tmax | 14 µs |
| Watchdog | 5 ms timeout, `has_bit` FALSE |
| `rtapi_app` | FIFO 98 on CPU 3 |
| Package temperature | 72 °C, zero throttle events |

`nohz_full` and `rcu_nocbs` were judged unnecessary at these numbers.

## Boot-time tuning service

`/etc/systemd/system/cpu-performance.service` is a `oneshot` unit that runs
`set-cpu-performance.sh` from the live lathe checkout. It sets the performance
governor, pins the clock to 2.4 GHz, enables C1 on cores 0–1 only, replaces
`fq_codel` with `pfifo_fast` on the Mesa interface, and moves the Realtek receive
path into a threaded NAPI kernel thread at SCHED_FIFO 70.

The threaded NAPI step exists because `r8169` handles its interrupt in hard-IRQ
context, so packet processing runs in `ksoftirqd` at normal priority and can be
delayed past the 2 ms servo period, producing `hm2: error finishing read`.

**Known weakness.** The unit runs the script out of the working checkout, so
switching branches on the lathe changes its boot-time tuning. The mill copy in
[files/mill-rt-tuning.sh](files/mill-rt-tuning.sh) installs to `/usr/local/sbin`
instead.

## Network

Two Realtek RTL8111/8168/8411 gigabit ports plus an unused Realtek wireless
device. NetworkManager holds two profiles:

| Profile | Interface | Address |
| --- | --- | --- |
| `MESA 7i96s` | `enp1s0` | manual `192.168.1.1/24`, no gateway, IPv6 ignored, autoconnect |
| `Internent via Ethernet` | `enp2s0` | DHCP, `192.168.0.193/24` at the time of the survey |

The 7i96s answers at `192.168.1.121`. Shop network and motion network are separate
physical ports, which is the arrangement to repeat on the mill.

## Graphics and display

GPU `8086:46d4`, Alder Lake-N. The `i915` module in kernel 6.1 lists only
46D0–46D2, so it never binds. There are no `/sys/class/drm` connectors, X falls
back to the EFI framebuffer and `xrandr` shows one `default` output. The mode is
therefore fixed by the BIOS at POST: the 15.6 inch USB-C touch monitor must be
powered before the PC boots and cannot be hot-plugged. The touch panel is a Goodix
`27c6:0529`.

This is a kernel-table gap for one specific GPU ID, not a general Debian 12
problem, and it is not expected on an EliteDesk.

## Peripherals

| Device | Detail |
| --- | --- |
| Logitech Logi Bolt receiver | USB `046d:c548`, managed by `solaar` 1.1.8+dfsg-2 |
| Bolt reset workaround | `/etc/udev/rules.d/99-logibolt-reset.rules` calls `usb_modeswitch -R` five seconds after the receiver appears |
| Apple Magic Trackpad 2 | USB `05ac:0265` |
| Touch screen | Goodix `27c6:0529` |
| Bluetooth | Realtek `0bda:b850` radio, `bluez` 5.66, `blueman` 2.3.5 |

The reset rule as written on the lathe is `RUN+="bin/sh -c '...'"`. udev resolves a
relative `RUN` path against `/usr/lib/udev`, so this invokes a program that does
not exist and the rule almost certainly never fires. It also calls
`/usr/bin/usb_modeswitch`, while the binary is at `/usr/sbin/usb_modeswitch`. The copy in
[files/99-logibolt-reset.rules](files/99-logibolt-reset.rules) uses an absolute
path and moves the delay out of the udev event. Neither version has been tested;
treat the whole workaround as unproven and see [peripherals.md](peripherals.md).

## Python

System `python3` is 3.11.2 and carries the Debian Qt and scientific packages,
including `python3-pyqt5` 5.15.9+dfsg-1, `python3-numpy` 1:1.24.2, `python3-scipy`
1.10.1, `python3-shapely` 1.8.5, `python3-pyqtgraph` 0.13.1 and `python3-matplotlib`
3.6.3.

On top of that, roughly fifty packages are installed into `~/.local` with
`pip --user --break-system-packages`, shadowing the Debian copies. That set is the
lathe runtime lock: NumPy 2.4.5, PyQtGraph 0.14.0, Matplotlib 3.10.9, SciPy 1.17.1,
Shapely 2.1.2, Build123d 0.10.0, cadquery-ocp 7.8.1.1.post1, VTK 9.3.1, pytest
9.2.0 and their dependencies. A separate Miniforge installation also sits ahead of
`/usr/bin` on `PATH`, so `python3` on an interactive shell resolves to 3.13.13
rather than the interpreter LinuxCNC uses.

Both of those are the reason the mill uses virtual environments instead. See
[runtime-deps.md](runtime-deps.md).

## Fonts

`fonts-jetbrains-mono` 2.242+ds-3, `fonts-inter` 4.0~beta7+ds-1, `fonts-dejavu-core`
2.37-6, with no fontconfig rules, at 1920 × 1080 and 96 DPI. The GUI's pixel layout
depends on these.

## Kernel package state

`linux-image-6.1.0-30-rt-amd64` 6.1.124-1 is the only installed real-time image,
but `linux-headers-rt-amd64` has tracked forward to 6.1.153-1 and installed the
6.1.0-40 headers. The `linux-image-rt-amd64` metapackage is not installed, so the
running kernel will never be replaced by an update. That is stable, which suits a
qualified machine, but it also means no security fixes reach the kernel. Decide
this deliberately on the mill rather than inheriting it by accident.

## Other installed software of note

`rt-tests` 2.4-1 and the LinuxCNC `latency-test`, `latency-histogram` and
`latency-plot` tools; `openssh-server` enabled; `git` 2.39.5 and `gh` 2.92.0;
Visual Studio Code, Google Chrome and Firefox ESR; `gparted`, `synaptic`, `gdebi`,
`grub-customizer`, `geany`, `vim-gtk3`, `galculator`, `atril`, `xclip`, `mlocate`,
`dos2unix`, `evtest`, `dmidecode`, `ethtool`, `usbutils`, `pciutils`,
`build-essential`, `dkms` and `linux-perf`.

`rtapi_app` and `linuxcnc_module_helper` are setuid root, which is how the uspace
build obtains real-time priority. No `/etc/security/limits.d` entries are needed
and none exist. The user account is in `sudo`, `dialout`, `audio`, `video` and
`adm`.

Extra apt sources present beyond Debian: LinuxCNC bookworm 2.9-uspace, a stale
LinuxCNC buster line, mesact, QtPyVCP, GitHub CLI, VS Code, Google Chrome and
openSUSE science:EtherLab. Only the first two matter for the mill.
