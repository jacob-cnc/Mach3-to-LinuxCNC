# BIOS settings for the mill PC

Suggestions for an HP EliteDesk, written against what measurably helped the lathe.
They are not verified on this hardware: HP's firmware is organised differently from
the mini PC the lathe runs, and the menu labels change between EliteDesk
generations and BIOS revisions. Match each item by **function**, not by the exact
wording below, and skip what the machine does not offer.

> **The mill PC has now been through this page.** What it actually offered, what
> was set and what does not exist on it is recorded in
> [as applied on the mill PC](#as-applied-on-the-mill-pc) at the foot of this
> page. Read that before the tables: four of the suggestions below have no
> counterpart in this machine's firmware.

Enter setup with **F10** during power-on, or **Esc** for the startup menu. The
relevant pages are under **Advanced**, with Secure Boot and TPM under **Security**.

## Before changing anything

1. Update to HP's current BIOS for the model. Firmware bugs in power management
   and fan control are a common source of latency spikes, and they are fixed in
   firmware, not in Linux.
2. Record the BIOS version and date, then photograph each page you change. A
   firmware update can silently restore defaults, and a machine that was qualified
   under one set of settings has to be re-checked under another.
3. Decide the settings before installing Debian. Storage mode and boot mode
   change what the installer sees.

## Required to install cleanly

| Setting | Suggested | Why |
| --- | --- | --- |
| SATA / storage mode | AHCI | RAID or Intel RST/Optane mode hides the disk from the Debian installer |
| Boot mode | UEFI only, legacy support off | Matches the lathe's EFI partition layout and the installer's default |
| Fast Boot | Disabled | Full POST initialises USB and the display properly; it also makes USB-stick boot and recovery predictable |
| Secure Boot | Leave enabled, with a fallback | Debian's signed kernels normally boot with it on. If the real-time kernel will not start, disable it and note that you did |

## Latency, in order of expected effect

| Setting | Suggested | Why, and what the lathe showed |
| --- | --- | --- |
| Extended Idle Power States | **Disabled** | Deep package idle states are the single biggest proven problem. The lathe needs `intel_idle.max_cstate=2` and keeps its real-time cores polling; waking from a deep state costs far more than the servo thread can spare. Proven on the lathe, in software |
| Runtime Power Management | **Disabled** | HP implements parts of this through SMIs, which stop all cores including isolated ones. Linux cannot see or schedule around an SMI |
| C-State Control / Package C-State limit | Limit to C1, if offered | Same reason as above, expressed per-package |
| Intel Turbo Boost | Disabled, then test | The lathe's N150 turbos to 3.6 GHz, hits about 83 °C and throttles continuously — more than 1700 events in two minutes — and the clock swings showed up as servo jitter. Its fix is a 2.4 GHz pin in software. An EliteDesk has a real cooler and may hold turbo without throttling, so measure it both ways and keep whichever gives the lower maximum jitter |
| SpeedStep / EIST | Leave enabled | Linux overrides it with the performance governor; disabling it in firmware sometimes locks the clock below base |
| SATA Power Management (ALPM) | Disabled | Link power transitions add latency on disk access during a program run |
| PCI Express Power Management (ASPM) | Disabled | ASPM exit latency lands directly in the Mesa Ethernet path |
| Hyper-Threading | See note below | — |
| Fan always on / fan idle mode | Always on | Steady airflow avoids the thermal ramp-and-throttle cycle that bit the lathe, and avoids fan-control SMIs |
| Intel AMT / Active Management Technology | Disabled | Management engine traffic generates SMIs and shares the network controller. Nothing in this project uses it |
| Thunderbolt, if present | Disabled | Hot-plug handling runs through firmware |
| Wake on LAN | Disabled | Not needed, and the motion port should do nothing but talk to the 7I95T |

### Hyper-threading

The lathe's N150 has no hyper-threading, so there is no evidence either way here.

Two defensible choices:

- **Disable it.** Core numbering then maps one-to-one onto physical cores, and
  `isolcpus` isolates what you think it isolates. Simplest to reason about.
- **Leave it on and isolate whole physical cores.** You keep the extra threads for
  the GUI and CAM work, but you must check `lscpu --extended` and isolate both
  siblings of each isolated core. Isolating one sibling while the other runs the
  desktop puts a competing thread inside your real-time core.

Decide once, write it down, and pick `isolcpus` to match. See
[rt-tuning.md](rt-tuning.md).

## Leave alone

Virtualisation (VT-x, VT-d), TPM, HP Sure Start and the other platform security
features have no bearing on servo latency. Audio can stay enabled; LinuxCNC uses
it for alerts. Keep every USB port enabled — the keyboard, the Logitech receiver
and the installer all need them.

## Power loss behaviour

"After Power Loss" — power on, stay off, or restore the previous state. Any of
them is reasonable; the point is to choose. A shop PC that silently reboots itself
after a brownout and comes up with the control software running is worth thinking
about before it happens rather than after.

## Display

The lathe cannot hot-plug its monitor, but that is a kernel gap for one specific
Alder Lake-N GPU ID and not a BIOS setting; see
[lathe-pc-survey.md](lathe-pc-survey.md). An EliteDesk's integrated graphics is
supported by the 6.1 `i915` driver, so normal detection should work. Confirm it
after installing with:

~~~sh
ls /sys/class/drm
xrandr
~~~

Real connector names and a mode list mean the driver bound. A single `default`
output means it did not, and the display mode is then whatever the BIOS set at
POST.

Set the desktop to 1920 × 1080 at 96 DPI once it works. The GUI's pixel layout was
checked at that size.

## After applying

Re-run `latency-test` for at least 30 minutes under load after each significant
BIOS change, and keep the results with the date and the settings they belong to.
A BIOS setting with no measurement attached is an opinion.

## As applied on the mill PC

HP EliteDesk 800 G2 DM 65W, BIOS N21 Ver. 02.63, read and written on 2026-12-18
and verified by reading the values back after a reboot. The as-found dump is
[records/bios-asfound-2026-12-18.tsv](records/bios-asfound-2026-12-18.tsv).

This machine exposes its whole BIOS through the `hp-bioscfg` driver at
`/sys/class/firmware-attributes/hp-bioscfg/attributes`, one directory per
setting, with no setup password set. Every change below was made by writing
`current_value` from Linux rather than through the F10 menus, which is why the
record is a dump rather than photographs. Changes take effect at the next boot,
so read them back after rebooting and do not trust the write alone.

### Changed

| Setting, as HP names it | From | To |
| --- | --- | --- |
| Extended Idle Power States | Enable | **Disable** |
| Runtime Power Management | Enable | **Disable** |
| SATA Power Management | Enable | **Disable** |
| PCI Express Power Management | Enable | **Disable** |
| Active Management (AMT) | Enable | **Disable** |
| Fast Boot | Enable | **Disable** |
| Wake On LAN | Boot to Hard Drive | **Disabled** |

### Deliberately not changed

- **Turbo-boost: left `Enable`.** The suggestion above is "disabled, then test",
  but that was written from a fanless N150 that throttled continuously. This
  EliteDesk has a real cooler, so the honest order is to measure with turbo on
  first and only disable it if the throttle counters or the jitter maximum say
  to. Decide it from `latency-test`, not from the lathe's result.
- **`Increase Idle Fan Speed(%)`: left 0.** See below — there is no "fan always
  on" item to set.
- **After Power Loss: left `Power Off`.** Jacob's decision, 2026-12-18. The
  controller does not come back by itself after a shop power cut.
- **Secure Boot: left enabled** (`Legacy Support Disable and Secure Boot
  Enable`); `mokutil --sb-state` confirms it is on. Debian's signed real-time
  kernel is expected to boot with it on, which is the fallback the table above
  describes. If it ever does not, disable it here and write down that you did.
- **VT-x, VT-d and TPM 2.0: left enabled**, per "Leave alone".

### Settings this machine does not offer

Four rows of the tables above have **no counterpart** in N21 02.63, so there is
nothing to skip-and-wonder-about later:

| Suggested setting | Status on this machine |
| --- | --- |
| C-State Control / package C-state limit | **Does not exist.** Idle depth is controlled only by `Extended Idle Power States`, plus `intel_idle.max_cstate=2` on the kernel command line. The command-line argument is doing the real work here, not the BIOS |
| SpeedStep / EIST | **Does not exist** as a separate item. Nothing to leave enabled; the `performance` governor is the only control |
| Hyper-Threading | **Does not exist**, and the question is moot: the i5-6500 has no hyper-threading at all. `lscpu --extended` shows CPU *n* on CORE *n* for all four, so `isolcpus=2,3` isolates two whole physical cores with no siblings left behind. The "Hyper-threading" section above needs no decision on this machine |
| Fan always on / fan idle mode | **Does not exist.** The only fan item is `Increase Idle Fan Speed(%)`, a percentage floor, left at 0. The 65W chassis fan runs continuously regardless, so the thermal ramp-and-throttle cycle the lathe suffered is not reproduced by leaving it there. Revisit only if the throttle counters are non-zero |
| Thunderbolt | Not fitted, no item |

### One more correction

"Update to HP's current BIOS for the model", under *Before changing anything*, was
already satisfied as found. 02.63 is the newest N21 BIOS HP publishes for this
model — SoftPaq `sp152286`, effective 2024-05-13, a security fix for
CVE-2022-37019 and CVE-2022-37020. **No update was applied, and none is
available.** Note that HP's N21 release notes say a newer BIOS cannot be
downgraded afterwards, so on this family the update step is a one-way door;
check the current version before taking it.
