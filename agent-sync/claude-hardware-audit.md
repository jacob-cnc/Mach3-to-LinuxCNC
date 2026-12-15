# Handoff — independent hardware compatibility audit (Claude)

### 2026-12-14 - Mesa 7I95T / SPINX1A compatibility audit

- **Changes** — Added [docs/hardware/compatibility-audit.md](../docs/hardware/compatibility-audit.md).
  Nothing else was touched: the README, [machine-baseline.md](../docs/machine-baseline.md), the
  [commissioning checklist](../commissioning/README.md), [HANDOFF.md](HANDOFF.md) and all existing
  configuration files are unmodified, as requested. Written against commit `61990f8`, on branch
  `claude/hardware-audit`.

- **Verified** — All ten repository photographs were examined directly. Both Mesa manuals and two
  MK100 manuals were fetched and their text extracted. Mesa's 7I95T firmware archive was downloaded
  and its generated `.pin` pinout files read.

  Headline results:

  1. **The firmware question is answered.** `7i95t_1pwmd` provides **5 step generators plus 1
     hardware PWM with direction**. The PWM lands on **TB4 pins 8–11**, i.e. the physical step/dir-5
     position, so it comes out of the buffered **5 V differential** driver — not the 3.3 V P1
     expansion port. Three axes are needed; two step generators are left spare.
  2. **Use `7i95t.zip`, not `7i95.zip`.** The 7I95T is an Efinix FPGA (`T20F256C4`) and takes `.bin`
     files; the 7I95 is Xilinx and takes `.bit`. They are not interchangeable.
  3. **The SPINX1A is a digital potentiometer, not a DAC.** It needs an external 5–21 V reference
     across `SP+`/`SP-` and outputs a wiper voltage on `SPV`. The MK100 already supplies exactly
     that on its `10V` terminal. SPINX1A draws ~3 mA; the MK100's 10 V rail is rated 10 mA. It
     fits, with about 3× margin. This is the single most favourable finding in the audit.
  4. **The VFD's run input will not take a 5 V signal.** `X1`–`X5` require **9–30 V**, 2.4 kΩ. The
     SPINX1A `CW` opto output must switch the VFD's 24 V rail, not a logic level.
  5. **The VFD is 110 V, not 220 V.** The full nameplate is legible in
     [angled-rating-plate.jpeg](../docs/hardware/photos/vfd/angled-rating-plate.jpeg):
     `MK100-1S2.2G-DK`, 2.2 kW, input **1PH AC100–110 V 20 A 50/60 Hz**, output **3PH AC0–110 V,
     0–600 Hz**. machine-baseline.md currently records only "an MK100 series drive rated at 2.2 kW".
     I did not edit that file; whoever owns it should fold this in.
  6. **Power is the gap.** The 7I95T runs from a single 5 V supply, 500 mA with no external load,
     and P3 will be damaged by anything else. The OEM XHC board was almost certainly USB-powered,
     so this rail probably does not exist in the cabinet. A ≥1.5 A 5 V supply and a 24 V field
     supply are the two most likely purchases.
  7. **`7i95t_1pwmd` assigns no pin to the SPINX1A ENABLE line**, which is active-low and gates both
     the analog output and the CW/CCW outputs. This needs a deliberate choice between a P1 GPIO
     (watch jumper W17's power-up state) and a TB5 isolated output. See §6.4 of the audit.

- **Correction, 2026-12-14 (owner).** An earlier draft of this note and of §8 of the audit listed a
  hardware E-stop as something still to be bought and built. **It already exists and is integrated
  on this machine**; photographs of the wiring are to follow. §8 item 3 and §10 Q9 have been
  rewritten accordingly — what is left is verifying what the existing chain interrupts, confirming
  it still drops the spindle once the VFD moves to terminal control, and deciding whether a spare
  contact should feed a 7I95T isolated input so LinuxCNC knows it has been hit. It is a
  verification item, not a purchase.

- **Open questions** — Ten are listed in §10 of the audit. The four that block the most work:
  what DC supplies the cabinet actually has; which drive is which axis and what each 8-way DIP bank
  is set to (the three banks are visibly *not* identical, and the photographs are not legible enough
  to transcribe); the screw lead and travel per axis; and the spindle nameplate, which sets the
  VFD's `P0-10` maximum frequency. All four need a person at the machine with power isolated.

- **Next step** — Photograph the cabinet's power supply and the spindle nameplate, and transcribe
  the three DIP banks with each drive labelled to its axis. Then the 5 V/24 V supply decision in §8
  and the microstepping decision in §9-R4 can both be closed. Separately, and before anything is
  rewired: transcribe the VFD's non-default parameters, because changing `P0-02` to terminal control
  is the point of no return for the working Mach3-era spindle setup.

**Caveats on this audit.** It is desk work. No measurement was taken and no continuity was traced.
Two documents contradict themselves and the audit says so rather than picking silently: the Mesa
7I95T manual names both W18 and W23 for the breakout-power jumper (p. 3 vs. p. 7), and the SPINX1A
manual gives its isolated output current as 50 mA in prose and 10 mA in the specification table
(design to 10 mA). The `FYDM504T-**YHY**` suffix has no manufacturer datasheet online at all — every
drive figure in §5 is from the base model or a reseller and is labelled Medium or Low confidence
accordingly. Do not derive step scaling from it.

**Coordination.** Codex was drafting the master project outline in parallel. This audit deliberately
proposes no plan changes and claims no commissioning item; it only supplies evidence. Reconcile §6
(firmware choice) and §8 (additional hardware) against that outline before either is treated as
settled.
