# Mill PC commissioning

Everything needed to take an HP EliteDesk from bare hardware to a controller PC
that can run the mill software. Hardware startup stays inhibited throughout. This
folder ends at a qualified PC; the [machine checklist](../README.md) governs
everything after that.

**Platform.** Debian 13 trixie, Python 3.13, LinuxCNC 2.9.10 and Debian's PyQt5 (Jacob, 17 December 2026: mill first, lathe later from a rollback image). The lathe still runs Debian 12 and LinuxCNC 2.9.6, so its survey describes a different platform from the one built here.

**Status.** Proposed. Every setting here is either copied from the working lathe
PC or taken from a manufacturer document. None of it has been applied to the mill
PC, and the mill PC has not been surveyed. Record what the EliteDesk actually does
as you go, and correct these files from the result.

| Document | What it covers |
| --- | --- |
| [Installation guide](install-guide.md) | The ordered procedure: BIOS, Debian 13, real-time kernel, LinuxCNC 2.9.10, network, tuning, mill software |
| [BIOS settings](bios-elitedesk.md) | Suggested firmware settings, why each one matters and which were proven on the lathe |
| [Software inventory](software-inventory.md) | Packages and utilities to install, with the versions observed on the lathe, and what to leave out |
| [Runtime dependencies](runtime-deps.md) | The versions this repository already pins, and how to satisfy them without copying the lathe's user packages |
| [Real-time tuning](rt-tuning.md) | Boot arguments, governor, idle states, network receive priority and latency acceptance |
| [Peripherals](peripherals.md) | Logitech Bolt keyboard and mouse, Bluetooth, display and touch input |
| [LinuxCNC 2.9.10](linuxcnc-2.9.10/README.md) | The pinned Debian 13 packages, held in this repository with published hashes |
| [PC checklist](checklist.md) | Sign-off list for the PC itself |
| [Lathe PC survey](lathe-pc-survey.md) | The as-found record this folder is derived from, read on 16 December 2026 |

## Scripts

Run [files/check-pc-setup.sh](files/check-pc-setup.sh) on the target at any point.
It only reads: no package, service or file is changed. It reports each target as
PASS, WARN or FAIL and exits non-zero if anything required is missing.

The remaining files in [files/](files) are drop-in copies of the lathe
configuration, adjusted for a different machine. Read the header of each one
before installing it. Nothing installs itself.

## Two rules carried over from the lathe

1. **The lathe PC is production.** Nothing in this folder changes it. The survey
   was read-only.
2. **Keep the system interpreter clean.** The lathe reached its dependency set
   with `pip --user`. The [mill runtime agreement](../../runtime/README.md)
   forbids that on the mill. Mill dependencies live in a virtual environment, so
   the mill PC can be rebuilt without guessing which packages came from where.
