# Software inventory for the mill PC

Use the [Trixie target](runtime-deps.md) for commissioning. Lathe-version columns below describe historical observations only. Confirm the current Trixie candidates independently.

## Control software

| Package | Mill target |
| --- | --- |
| linuxcnc-uspace, linuxcnc-uspace-dev, linuxcnc-doc-en | 1:2.9.10 from the LinuxCNC Trixie repository |
| python3, python3-venv | Debian 13 system Python 3.13 |
| python3-pyqt5 | Trixie PyQt5 and system Qt |
| mesaflash | Record Trixie candidate |

## Real-time kernel and measurement

| Package | Lathe version | Notes |
| --- | --- | --- |
| `linux-image-rt-amd64` | not installed on the lathe | Install the **metapackage** on the mill, see the guide |
| `linux-headers-rt-amd64` | 6.1.153-1 | Needed by `halcompile` and by DKMS |
| `rt-tests` | 2.4-1 | `cyclictest` and friends |

LinuxCNC's own `latency-test`, `latency-histogram` and `latency-plot` arrive with
`linuxcnc-uspace`.

## Desktop

| Package | Lathe version | Notes |
| --- | --- | --- |
| `task-xfce-desktop` | 3.73 | Chosen during installation |
| `xfce4` | 4.18 | |
| `lightdm` | 1.26.0-8 | With `lightdm-gtk-greeter` |
| `fonts-jetbrains-mono` | 2.242+ds-3 | The GUI's monospace face; affects pixel layout |
| `fonts-inter` | 4.0~beta7+ds-1 | The GUI's UI face; affects pixel layout |
| `fonts-dejavu-core` | 2.37-6 | Debian default, already present |

The two display fonts are part of the [runtime agreement](../../runtime/README.md),
not a preference. Layout comparisons against the lathe are only valid with the same
faces at 1920 × 1080 and 96 DPI.

## Peripheral support

| Package | Lathe version | Notes |
| --- | --- | --- |
| `solaar` | 1.1.8+dfsg-2 | Logitech Unifying and Bolt receivers: pairing, battery, per-device settings |
| `usb-modeswitch` | 2.6.1-3+b1 | Used by the Bolt receiver reset workaround |
| `usbutils` | 1:014-1+deb12u1 | `lsusb` |
| `evtest` | 1:1.35-1 | Confirms which input device a key or button actually comes from |
| `bluez` | 5.66-1+deb12u2 | Only if Bluetooth peripherals are used |
| `blueman` | 2.3.5-2+b1 | Bluetooth tray applet |

See [peripherals.md](peripherals.md) for how these are used.

## Hardware and network diagnostics

| Package | Lathe version | Purpose |
| --- | --- | --- |
| `ethtool` | 1:6.1-1 | Driver identity, link state, ring and coalescing settings on the Mesa port |
| `pciutils` | 1:3.9.0-4 | `lspci`, identifying the network and graphics controllers |
| `dmidecode` | 3.4-1 | Board, BIOS version and memory inventory for the survey |
| `mesa-utils` | 8.5.0-1 | `glxgears` and `glxinfo`, used as graphics load during latency testing |
| `linux-perf` | 6.1.153-1 | Only when something needs explaining |
| `network-manager` | 1.42.4-1+deb12u1 | Holds the static motion-port profile |
| `nftables` | present on the lathe | Debian default firewall; leave as installed |

## System utilities

| Package | Lathe version | Purpose |
| --- | --- | --- |
| `build-essential` | 12.9 | Required by `halcompile` for real-time components |
| `dkms` | 3.0.10-8+deb12u1 | Only if an out-of-tree driver is ever needed |
| `git` | 1:2.39.5-0+deb12u3 | This repository on the machine |
| `gh` | 2.92.0 | GitHub CLI, third-party repository. Optional |
| `openssh-server` | 1:9.2p1-2+deb12u7 | Log collection from the shop network |
| `gparted` | 1.3.1-1 | Disk work during recovery |
| `synaptic` | 0.91.3 | Finding out what is actually installed, and why |
| `gdebi` | 0.9.5.7+nmu6 | Installing a local `.deb` with its dependencies |
| `xclip` | 0.13-2 | Copying output into reports |
| `dos2unix` | 7.4.3-1 | Earned its place: a CRLF setup script from a Windows export caused a Debian trial to exit 127 |
| `mlocate` | 1.1.18-1 | |
| `vim-gtk3` | 2:9.0.1378-2+deb12u2 | |
| `geany` | 1.38-1+b1 | Light editor for G-code and HAL files at the machine |
| `galculator` | 2.1.4-1.2 | |
| `atril` | 1.26.0-2+deb12u3 | Reads the Mesa manuals and the wiring PDFs offline |

Use the [installation guide](install-guide.md) and review the Trixie package transaction. The previous bulk command pinned Bookworm versions.

## Deliberately left out

The lathe has these. The mill PC should not, at least not without a reason
recorded here.

| Software | Why not |
| --- | --- |
| `pip --user` packages | About fifty packages in `~/.local` shadow the Debian ones on the lathe. The [runtime agreement](../../runtime/README.md) requires virtual environments on the mill instead, so the machine can be rebuilt from the repository |
| Miniforge or Conda | Can mask the controller interpreter even with the same Python minor version |
| `mesact` | Generates LinuxCNC configurations. The mill configuration is written by hand in this repository, and a generator would silently overwrite reviewed work |
| `hostmot2-firmware-*` | Images for PCI cards. The 7I95T images are in [reference/mesa/7i95t](../../reference/mesa/7i95t) with published hashes |
| QtPyVCP repository | The mill GUI is this project's own PyQt5 application |
| LinuxCNC `buster` apt line | Stale on the lathe, wrong release, no purpose |
| Google Chrome, VS Code | Development tools. Editing happens elsewhere and reaches the machine through git |
| openSUSE `science:EtherLab` | EtherCAT, which this machine does not use |
| `interception-tools`, `isenkram` | Input remapping and firmware suggestion tools, unused and disabled on the lathe |
| `unattended-upgrades` | Updates on a qualified machine are a deliberate act followed by a latency re-check |
| `irqbalance` | Would undo the `irqaffinity` boot argument |
| Screensaver and display power management | Disabled as a safety matter, not a preference |

## Checking what you got

Verify installed versions using [runtime dependencies](runtime-deps.md).

To produce a comparable record for the survey, as on the lathe:

~~~sh
apt-mark showmanual | sort > /tmp/mill-manual-packages.txt
~~~
