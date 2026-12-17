# Mill PC commissioning

Everything needed to take an HP EliteDesk from bare hardware to a controller PC
that can run the mill software. Hardware startup stays inhibited throughout. This
folder ends at a qualified PC; the [machine checklist](../README.md) governs
everything after that.

**Status.** Proposed. Every setting here is either copied from the working lathe
PC or taken from a manufacturer document. None of it has been applied to the mill
PC, and the mill PC has not been surveyed. Record what the EliteDesk actually does
as you go, and correct these files from the result.

| Document | What it covers |
| --- | --- |
| [Installation guide](install-guide.md) | The ordered procedure: BIOS, Debian 13, real-time kernel, LinuxCNC 2.9.10, network, tuning, mill software |
| [BIOS settings](bios-elitedesk.md) | Suggested firmware settings, why each one matters and which were proven on the lathe |
| [Software inventory](software-inventory.md) | Packages and utilities to install, with the versions observed on the lathe, and what to leave out |
| [Runtime dependencies](runtime-deps.md) | System Python 3.13, PyQt5, package provenance and qualification gaps |
| [Real-time tuning](rt-tuning.md) | Boot arguments, governor, idle states, network receive priority and latency acceptance |
| [Peripherals](peripherals.md) | Logitech Bolt keyboard and mouse, Bluetooth, display and touch input |
| [LinuxCNC 2.9.6](linuxcnc-2.9.6/README.md) | Archive only for historical Bookworm trials |
| [PC checklist](checklist.md) | Sign-off list for the PC itself |
| [Lathe PC survey](lathe-pc-survey.md) | The as-found record this folder is derived from, read on 16 December 2026 |

## Scripts

The [Trixie qualification notes](runtime-deps.md) identify legacy scripts and packages. The existing setup checker, package pin and apt source target Bookworm. They cannot qualify the new target.

## Two rules carried over from the lathe

1. **The lathe PC is production.** Nothing in this folder changes it. The survey
   was read-only.
2. **Keep the system interpreter clean.** The lathe reached its dependency set
   with `pip --user`. The [mill runtime agreement](../../runtime/README.md)
   forbids that on the mill. Mill dependencies live in a virtual environment, so
   the mill PC can be rebuilt without guessing which packages came from where.
