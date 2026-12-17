# Peripherals

Keyboard, mouse, display and input devices for the mill PC. The Logitech hardware
is the same family as the lathe's, so its support is known; the display situation
is expected to be better than the lathe's, not worse.

**These are setup devices, not control devices.** The
[initial profile](../../README.md#intended-architecture) has no keyboard or screen
jog. Start and Pause come from the 7I95T, and the handwheels and overrides come
later from the 7I73 panel. A keyboard that disconnects mid-session must never be
able to leave the machine in motion.

## Logitech keyboard and mouse

`solaar` is the compatibility utility. It handles Unifying and Logi Bolt receivers
and the devices paired to them: pairing and unpairing, battery level, and the
per-device settings the Windows software would otherwise be needed for.

~~~sh
sudo apt install -y solaar
~~~

Debian 12 ships 1.1.8+dfsg-2, which is what the lathe runs with a Logi Bolt
receiver (`046d:c548`). It installs its own udev rules, so no group membership or
manual permission work is needed.

Useful commands:

~~~sh
solaar show                    # every receiver and paired device, with firmware and battery
solaar pair                    # pair a new device to the receiver
solaar config DEVICE           # list and change that device's settings
~~~

Settings worth setting deliberately on a shop machine:

- **F-key swap / Fn lock** on MX Keys and similar boards, so function keys are
  function keys without a modifier.
- **Smooth scrolling and scroll-wheel ratchet** on MX-series mice, which otherwise
  make the G-code preview scroll unpredictably.
- **Pointer acceleration.** Turn the flat profile on in the Xfce mouse settings.
  Acceleration makes a touch-up on a small on-screen control harder than it needs
  to be.

If `solaar show` does not recognise a newer device, the Debian version is the
limit, not the hardware. Prefer a Debian backport over `pip`; installing Python
packages outside a virtual environment is what the
[runtime agreement](../../runtime/README.md) exists to prevent.

### Receiver placement

Plug the Bolt receiver into a **USB 2.0** port, or into a short extension lead
that keeps it away from the cabinet. USB 3 ports radiate broadband noise in the
2.4 GHz band and sit right on top of the receiver's own channel, and a VFD two
feet away does not help. A dropout on a wireless keyboard is cheap to prevent and
tedious to diagnose.

Keep a wired USB keyboard with the machine as well. BIOS work, recovery and the
moment the receiver is being re-paired all go easier with one.

### Receiver reset workaround

The lathe carries a udev rule that resets the Bolt receiver five seconds after it
appears:

    ACTION=="add", ATTR{idVendor}=="046d", ATTR{idProduct}=="c548", RUN+="bin/sh -c 'sleep 5 && /usr/bin/usb_modeswitch -v 046d -p c548 -R'"

Three problems with it. udev resolves a relative `RUN` path against
`/usr/lib/udev`, so `bin/sh` names a program that does not exist and the rule
almost certainly never fires — which also means the lathe has no evidence that the
reset was ever needed. The binary it would call is at `/usr/sbin/usb_modeswitch`,
not `/usr/bin`, so the inner command would fail too. And a five second `sleep`
inside `RUN` blocks the udev event queue if it does run.

[files/99-logibolt-reset.rules](files/99-logibolt-reset.rules) fixes all three:
absolute paths that exist, and the delay handed to a transient systemd unit so
udev returns immediately.

**Install it only if the mill reproduces the symptom** — the receiver enumerating
but not passing input until it is unplugged and replugged. Try the plain Debian
`solaar` installation first.

## Bluetooth

The lathe has a Realtek radio with `bluez` and `blueman` installed. For the mill,
prefer the Bolt receiver: it reconnects faster after a reboot, works in the BIOS,
and does not depend on a service being up. Install `bluez` and `blueman` only if
something actually needs them.

## Display

Confirm the graphics driver bound properly, which is the lathe's one real display
defect:

~~~sh
ls /sys/class/drm
xrandr
~~~

Named connectors such as `card0-HDMI-A-1` and a real mode list mean `i915` bound
and hot-plug works normally. A single `default` output means it did not, the
display is on the EFI framebuffer, and the mode is fixed by the BIOS at POST — the
lathe's situation, caused by kernel 6.1's `i915` not listing the Alder Lake-N GPU
ID `8086:46d4`. An EliteDesk's integrated graphics is supported by that driver, so
this is not expected here.

Use the 15.6-inch 1920 x 1080 panel at 96 logical DPI as the primary layout. Verify first launch, relaunch and return from a larger or scaled display without manually resizing either application. The GUI's pixel layout was checked at that size with
JetBrains Mono and Inter, and layout comparisons against the lathe are only
meaningful at the same settings.

Turn off display power management and the screensaver in the Xfce power manager.
A controller that blanks part-way through a cycle is a safety problem, not an
inconvenience.

## Touch input

If a touch monitor is used, confirm the panel and map it to the right output,
because an unmapped touchscreen on a multi-head machine sends taps to the wrong
screen:

~~~sh
xinput list
xinput map-to-output DEVICE_ID OUTPUT_NAME
~~~

The lathe's panel is a Goodix `27c6:0529` over USB on a 15.6 inch USB-C monitor.

## Identifying a device

When a key, button or axis does not do what it should, find out which device it
actually comes from before changing any configuration:

~~~sh
lsusb
sudo evtest          # pick the device, press the key, watch the events
~~~

This matters later for the 7I73 panel, where a stray input device and a panel
input can produce the same symptom.

## Record

Add the final peripheral list — receiver, keyboard and mouse models, firmware
versions from `solaar show`, monitor, and any touch panel — to the
[checklist](checklist.md), and note anything that needed a workaround.
