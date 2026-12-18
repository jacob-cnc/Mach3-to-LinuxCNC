# Peripherals and display, as found and as set — 2026-12-18

Recorded on MillingMachine during PC commissioning. Checklist section:
Peripherals. See [peripherals.md](../peripherals.md).

## Logitech input (checklist 76)

Bolt receiver `046d:c548` on USB, driver `hid-generic` (the Debian 6.12 rt
kernel's `hid-logitech-dj` carries no `c548` alias). Keyboard, mouse and
multitouch endpoints all enumerate and work.

| Device | Kind | Model / WPID | Firmware | Battery | State |
| --- | --- | --- | --- | --- | --- |
| ERGO M575S Trackball | trackball | B041 / B04100000000 | BL1 40.01.B0009, RBM 19.01.B0009 | 100% | online |
| MX Keys for Business | keyboard | B380 / B38000000000 | — | 60% | online |
| MX MCHNCL | keyboard | — | — | — | paired, offline |

Receiver serial `36394430414341454238323337334341`; 3 of 6 pairing slots used.

## Settings applied (checklist 79)

- **Fn lock:** MX Keys `fn-swap` was `True` (F1–F12 needed Fn held for the
  standard function). Set to `False`, so F1–F12 are function keys unmodified.
  This matters beyond preference: Axis binds F1 to E-stop and F2 to machine
  on, and neither should need a modifier.
- **Pointer acceleration:** flat profile. `libinput Accel Profile Enabled` was
  `1, 0, 0` (adaptive), now `0, 1, 0`. Made persistent in
  `/etc/X11/xorg.conf.d/90-mill-pointer.conf` rather than a per-user Xfce
  setting, so it survives a different login.
- **Scroll ratchet / smart shift:** not applicable. The M575S reports these
  features absent (`hi-res-scroll`, `scroll-ratchet`, `smart-shift`,
  `hires-smooth-*` all in Solaar's `_absent` list). Only `lowres-scroll-mode`
  exists and is left `False`. The guide's MX-series advice has nothing to act
  on for this trackball.

## Button remap (operator preference)

Back button = copy, Forward button = paste, via Solaar diversion plus
`~/.config/solaar/rules.yaml`. Terminal-aware: Ctrl+Shift+C/V in
`xfce4-terminal` and `xterm`, plain Ctrl+C/V elsewhere.

## Receiver reset workaround (checklist 80)

**Not installed — symptom not reproduced.** The receiver enumerates and
passes input normally from a cold boot and across replug. Per peripherals.md
the rule goes in only if the mill reproduces the fault, so
`99-logibolt-reset.rules` stays uninstalled. Recorded here as the
"noted either way" the checklist asks for.

## Bluetooth

**No Bluetooth radio on this machine.** The Intel Wireless 8260 at 01:00.0
(`8086:24f3`, subsystem `8086:0010`) provides Wi-Fi over PCIe; its Bluetooth
side is a separate USB function that never enumerates (nothing at
`8087:0a2b`, and `rfkill list` shows only `phy0: Wireless LAN`). Not a BIOS
lockout: `M.2 WLAN!BT` = Enable, `Restrict USB Devices` = Allow all, every
front and rear USB port enabled. The M.2 E-key slot's USB pins appear not to
be wired in this EliteDesk DM chassis. Only warm reboots have been tried.

Jacob's decision 2026-12-18: **leave Bluetooth disabled.** `bluetooth.service`,
`blueman-mechanism.service`, `bluetooth.target` and the user `obex.service` are
masked; blueman's applet is suppressed; `bluetooth`/`bnep` modules unloaded.
Packages remain installed but inert. A USB dongle is the fix if it is ever wanted.

## Display (checklist 81, 82)

**The attached panel is a temporary monitor, not the machine's 15.6-inch
screen.** Checklist items 82 and 96 cannot be signed off against it.

| Measure | As attached 2026-12-18 | Target (15.6-inch panel) |
| --- | --- | --- |
| Connector | DP-1 (`card0-DP-1`, connected) | — |
| Resolution | 1920 x 1080 @ 60 Hz | 1920 x 1080 |
| Physical size | 409 x 230 mm (~18.5 in) | ~15.6 in |
| Physical density | ~119 DPI | ~141 DPI |

DRM connectors present and `xrandr` lists modes, so item 81 is satisfied
regardless of which panel is plugged in:

~~~
card0-DP-1               connected
card0-DP-2               disconnected
card0-DP-3               disconnected
card0-HDMI-A-1           disconnected
card0-HDMI-A-2           disconnected
~~~

Modes offered on DP-1:

~~~
DP-1 connected 1920x1080+0+0 (normal left inverted right x axis y axis) 409mm x 230mm
   1920x1080     60.00*+ 100.00    74.97    60.00    50.00    59.94  
   1680x1050     59.88  
   1680x945      60.02  
   1600x900      60.00  
   1280x1024     60.02  
   1440x900      59.90  
   1366x768      60.00  
   1280x720      60.00    50.00    59.94  
   1024x768      60.00  
   800x600       60.32  
   720x480       60.00    59.94  
~~~

## Fonts (checklist 82)

~~~
fonts-dejavu-core 2.37-8
fonts-inter 4.1+ds-1
fonts-jetbrains-mono 2.304+ds-5
~~~
