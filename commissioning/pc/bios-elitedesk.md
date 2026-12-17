# BIOS settings for the mill PC

Suggestions for an HP EliteDesk, written against what measurably helped the lathe.
They are not verified on this hardware: HP's firmware is organised differently from
the mini PC the lathe runs, and the menu labels change between EliteDesk
generations and BIOS revisions. Match each item by **function**, not by the exact
wording below, and skip what the machine does not offer.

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
