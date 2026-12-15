# Hardware compatibility audit — Mesa 7I95T + SPINX1A against the existing 3040 mill

Independent audit, 2026-12-14. Nothing here has been measured on the machine. Every row is
sourced from a photograph in this repository or from a manufacturer document fetched during the
audit, and each finding carries a confidence level.

**Confidence scale**

| Level | Meaning |
| --- | --- |
| High | Stated in an OEM manual or legible on an in-repo photograph of the installed part. |
| Medium | From a manufacturer or reseller source for the same model family, not the exact part/variant. |
| Low | Inference from circumstantial evidence. Treat as a hypothesis to test. |

---

## 1. Summary

The purchased pair is electrically appropriate for this machine. No show-stopper was found.
Four things need to be bought or built before commissioning, and five questions need a meter on
the machine.

**Verdict by interface**

| Interface | Verdict | Confidence |
| --- | --- | --- |
| 7I95T → stepper drives (step/dir) | Compatible. 5 V, 24 mA buffered outputs drive the drives' 220 Ω opto inputs directly. | High |
| 7I95T firmware: hardware PWM **and** ≥3 stepgens | Solved. `7i95t_1pwmd` gives 5 stepgens + 1 PWM/dir. | High |
| 7I95T → SPINX1A (PWM/DIR/ENA, 5 V TTL) | Compatible, but the ENABLE line needs a pin the chosen firmware does not pre-assign. | High |
| SPINX1A → MK100 VFD analog speed | Compatible. SPINX1A is a *digital potentiometer* and the VFD already supplies the 10 V reference a pot would use. | High |
| SPINX1A → MK100 VFD run/direction | Compatible, but the VFD's X inputs need 9–30 V, not a dry 5 V signal. Wiring must be re-planned, not reused. | High |
| Power | **Gap.** The 7I95T needs a 5 V supply that the cabinet does not obviously have today. | Medium |
| Machine inputs (limits/home) | Compatible in principle; the existing switch topology is undocumented. | Low |

---

## 2. Hardware actually installed

| Item | Identification | Source | Confidence |
| --- | --- | --- | --- |
| Motion controller (to be removed) | XHC `MKS-V-V04.PCB`, sticker `20200410 MKS3-V`, `ARM:V3.1 F3:V1.0 FP:V02`, Xilinx Spartan-6 | [board-overview.jpeg](photos/controller/board-overview.jpeg), [axis-terminals.jpeg](photos/controller/axis-terminals.jpeg) | High |
| Stepper drives (×3) | `FYDM504T-YHY`, S/N 2020061102**80**/**92**/**89**XFYN | [driver-labels.jpeg](photos/steppers/driver-labels.jpeg), [driver-dip-switches.jpeg](photos/steppers/driver-dip-switches.jpeg) | High |
| Stepper motor | FOYO `FY56EL300B-8P`, 56 mm (NEMA 23) frame, 8-lead | [fy56el300b-8p-nameplate.png](photos/steppers/fy56el300b-8p-nameplate.png) | High |
| VFD | `MK100-1S2.2G-DK`, 2.2 kW, **INPUT 1PH AC100–110 V 20 A 50/60 Hz**, **OUTPUT 3PH AC0–110 V, 0–600 Hz** | [angled-rating-plate.jpeg](photos/vfd/angled-rating-plate.jpeg) (full plate legible), [model-and-power.jpeg](photos/vfd/model-and-power.jpeg) | High |

**Correction to the existing baseline.** [machine-baseline.md](../machine-baseline.md) records the VFD
only as "an MK100 series drive rated at 2.2 kW". The angled plate photo is fully legible and gives
the complete model and ratings, including that this is a **110 V single-phase** drive with a
**0–110 V three-phase output**, not a 220 V one. This matters for mains planning (20 A at 110 V),
for any replacement drive, and for the spindle's own voltage rating. *(Confidence: High. Not applied
to machine-baseline.md — that file is out of scope for this audit.)*

### 2.1 How the OEM controller drives the step/dir pairs

The MKS3-V terminal legend reads, left to right:
`0V 0V | O-4 O-3 O-2 O-1 | X-D X-P +5V | Y-D Y-P +5V | Z-D Z-P +5V | A-D A-P +5V`
([axis-terminals.jpeg](photos/controller/axis-terminals.jpeg), High).

So each axis gets **direction, pulse and a +5 V rail** — the classic common-anode arrangement in
which the drive's `PUL+`/`DIR+` sit at +5 V and the controller sinks `PUL-`/`DIR-`. The 7I95T can
reproduce this exactly (§3.1). `O-1`…`O-4` are the four general outputs/inputs; what is wired to
them is not legible and is an open question (§7).

### 2.2 How the VFD is wired today

Control terminal rows, legible in [control-and-power-wiring.jpeg](photos/vfd/control-and-power-wiring.jpeg):

```
row 1:  GND  AI1  AI2  10V  X1  X2  X3  X4  X5
row 2:  AO1  +485-  COM  SEL  24V  Y1  TA  TC
power:  PE  PE  R/L  S  T/N  +DC  PB  U  V  W
```

Visible wiring: black → `GND`, green → `AI1`, red → `10V`, blue → `X1`. A metal shorting bar sits
on row 2 between the `COM`/`SEL`/`24V` group ([terminal-labels.jpeg](photos/vfd/terminal-labels.jpeg)).

That is a textbook 0–10 V speed-pot plus a single FWD run contact on `X1` — which is exactly the
topology the SPINX1A is built to replace (§4). *(Confidence: High for the labels and wire colours;
Medium that the blue wire on X1 is the run signal rather than something else.)*

---

## 3. Mesa 7I95T

Source: [7I95T manual V1.2](http://www.mesanet.com/pdf/parallel/7i95tman.pdf), fetched 2026-12-14,
text extracted locally. Page numbers below are the manual's own footer numbers.

### 3.1 Step/direction outputs — compatible

| Spec | Value | Page |
| --- | --- | --- |
| Channels | 6 (0–3 on TB3, 4–5 on TB4) | 1, 10–11 |
| Output type | Buffered **5 V** complementary differential pairs | 1, 15 |
| Drive | 24 mA; `V_OH` ≥ 4 V at 10 mA source, `V_OL` ≤ 1 V at 10 mA sink | 42 |
| Max step rate | 10 MHz | 1, 42 |
| Single-ended use | "connect to just one of the STEP and DIR signal outputs … The input common signal on drives with single ended inputs connects to the 7I95Ts GND or 5VP pins depending on the drive type." | 15 |
| 5 V for field wiring | `+5VP` pins on TB3/TB4, PTC short-circuit protected | 10–11 |

Against the FYDM504T's opto inputs (§5): **compatible, with margin**. The recommended wiring
mirrors the OEM scheme — tie each drive's `PUL+`/`DIR+` to a TB3 `+5VP` pin and run `STEPn-`/`DIRn-`
to `PUL-`/`DIR-`. At ~16 mA through a 220 Ω input the 7I95T is sinking well inside its 24 mA rating.
*(Confidence: High for the Mesa side; Medium for the 220 Ω figure — see §5.)*

### 3.2 Power — this is the main gap

> "The 7I95T runs from a single 5V supply" (p. 1). "Do not supply any voltage other than 5V to P3!"
> (p. 6). Host supply **4.75–5.25 VDC, up to 500 mA with no external load** (p. 42).

5 V may be applied at P3 or at TB4 (p. 24). The card's `+5VP` field pins, the SPINX1A's ~50 mA, and
any encoder all draw from that same rail. A **regulated 5 V supply with ≥1.5 A of headroom** is
required. The OEM MKS3-V was almost certainly USB-powered from the PC, so this rail probably does
not exist in the cabinet today. *(Confidence: High that a 5 V supply is needed; Medium that the
cabinet lacks one — the DC supply feeding the drives is not photographed and has not been
identified.)*

**Do not** try to run the 7I95T from the drives' DC bus without a regulator; the FYDM504T family
runs on 24–50 V DC.

### 3.3 Isolated I/O — fine for limits and homes

- 24 isolated inputs (TB6 0–15, TB5 16–23), 6 isolated outputs (TB5). (pp. 12–13, 16)
- Inputs: 4–36 V, 4.7 kΩ series, ~5 mA at 24 V, threshold ~3 V, **not suited above ~4 kHz**. Each
  *pair* shares one common pin, so sinking and sourcing can be mixed per pair. (pp. 17, 42)
- Outputs: floating MOSFET SSRs, 36 V / 2 A max, **not short-circuit protected** — Mesa asks for a
  2–5 A fuse or current-limited supply, and a flyback diode on inductive loads. Reversed polarity
  leaves an output stuck on. (pp. 17, 42)
- Isolated inputs 0–7 carry 4 MPG quadrature channels in standard firmware (p. 17).

A separate **24 V field supply** is the conventional choice here. It could be borrowed from the
VFD's own `24V` terminal, but that couples the VFD's control ground into the machine I/O and
partly defeats the isolation; a dedicated supply is better. *(Confidence: High on specs, Medium on
the recommendation.)*

### 3.4 Expansion connector P1 — usable, with a caveat

26-pin header, DB25-compatible pinout, I/O 41–57 (p. 7). Two things matter:

- **P1 outputs are 3.3 V, not 5 V.** "even though the 7I95T expansion I/O can tolerate 5V signal
  inputs, its outputs will not swing to 5V … push pull CMOS that will drive to the output supply
  rail of 3.3V … when driving an LED that has its anode connected to 5V, in such devices as OPTO
  isolators … the 3.3V high level may not completely turn the LED off." (p. 24)
- **P1 pin states at power-up and after a watchdog bite are set by jumper W17** (all pins pulled up
  to 5 V or down to GND through 4.7 kΩ). Mesa explicitly warns to design external circuitry so that
  this initial state is safe (pp. 3, 24).

Note a **documentation inconsistency in the Mesa manual itself**: the prose on p. 3 says "Jumper W23
controls the breakout power option" while the table immediately below, and p. 7, both name **W18**.
p. 14 separately uses W23 for RS-485 termination. Treat **W18** as the breakout-power jumper and
verify against the board silkscreen. *(Confidence: High that the manual is inconsistent; Medium
that W18 is the correct one.)*

### 3.5 Other

- FPGA: Efinix Trion `T20F256C4` (p. 18). **This is why 7I95 firmware is not 7I95T firmware** — see §6.
- Default IP `192.168.1.121`, or EEPROM, or BootP, by jumpers W5/W6 (p. 18). A **dedicated NIC** on
  the LinuxCNC PC is the normal requirement for `hm2_eth`; the manual does not say so, and this
  audit did not confirm the PC's hardware.
- Encoders: 6 channels, differential or single-ended by jumper (default **differential**, p. 2);
  max resolvable count rate ~3 MHz because of signal multiplexing (p. 15).
- Frame ground: the top-left mounting hole near the RJ-45 **must** be bonded to earth/frame for
  ESD/EMI (p. 6). On a machine with a 2.2 kW VFD a metre away, this is not optional.

---

## 4. Mesa SPINX1A

Source: [SPINX1A manual V1.1](http://www.mesanet.com/pdf/adapter/spinx1aman.pdf), fetched
2026-12-14.

### 4.1 The important finding: it is a digital potentiometer, not a DAC

> "The SPINx1A is a one channel isolated digital potentiometer intended for spindle control … VOUT
> is a buffered analog voltage proportional to the PWM input **and the externally supplied analog
> reference voltage (5 to 21 VDC)**." (p. 1)

> "SP+ being the positive end of the potentiometer, SPV being the wiper and SP- being the negative
> end … The voltage supplied between SP+ and SP- must be between 5VDC and 21VDC with SP+ always
> being more positive than SP-." (p. 4)

It produces no voltage of its own. **The VFD must supply the reference.** The MK100 has exactly
that: a `10V` terminal intended for an external potentiometer. So the mapping is:

| SPINX1A TB2 | MK100 terminal | Note |
| --- | --- | --- |
| `SP+` (pin 3) | `10V` | the pot's "top" |
| `SPV` (pin 2) | `AI1` | the wiper — the speed command |
| `SP-` (pin 1) | `GND` | the pot's "bottom" |

**Current budget — this is the one tight number.** The MK100's `10V` rail is rated
"maximum output current: **10 mA**" and "potentiometer resistance range: 1 k–5 kΩ"
([MK100 simple manual](https://cncdrive.com/downloads/MK100_manual.pdf), p. 3). The SPINX1A's
analog supply current is "~3 mA", constant with duty cycle, specified max 3 mA (manual pp. 1, 6).
3 mA into a 10 mA budget — **fits, with roughly 3× margin**. (The SPINX1A's predecessor SPINX1 drew
a current that varied with duty cycle; the A revision fixing that is what makes this clean.)
*(Confidence: High.)*

Also in the SPINX1A's favour: `AI1` presents 22 kΩ input impedance (MK100 series manual, p. 10),
which is a light load on the wiper.

### 4.2 Input side — 5 V TTL on a screw terminal

TB1, 6-pin 3.5 mm (p. 3):

| Pin | Function | Level |
| --- | --- | --- |
| 1 | GND | |
| 2 | GND | |
| 3 | PWM | **active high** |
| 4 | ENABLE | **active LOW** |
| 5 | DIR | high = CW |
| 6 | +5 V | |

- Draws **~50 mA at 5 V**, taken from TB1 pins 1 and 6 (p. 4).
- PWM is "terminated with 220/330 ohm termination resistors for signal fidelity" (p. 4).
- "The optimum PWM frequency is approximately 20KHz" — higher gives less ripple but more
  non-linearity, lower gives better linearity but more ripple (p. 4). Non-linearity spec is 1 % at
  20 kHz (p. 6).
- Analog output is gated by ENABLE and "forced to = SP-" when ENABLE is not asserted (p. 4).

Because TB1 is screw terminals carrying plain TTL, the SPINX1A is **host-agnostic** — there is no
"does it plug into a 7I95T" question to answer. It needs three 5 V logic signals and 5 V power from
anywhere. *(Confidence: High.)*

### 4.3 Output side — isolated opto outputs

Three isolated outputs: `ENA`, `CW`, `CCW`, plus the analog. They are "OPTO coupler Darlington
transistors … all isolated from one another … will switch a maximum of **50 mA at 0 to 100 VDC**"
(p. 5). Specification table gives isolated output current max 10 mA / switch voltage 100 VDC (p. 6)
— **the manual contradicts itself on current (50 mA in prose, 10 mA in the table)**. Design to the
lower figure. *(Confidence: High that the contradiction exists; High that 10 mA is the safe number.)*

Logic (p. 5):

| ENABLE in | DIR in | ENA out | CW out | CCW out |
| --- | --- | --- | --- | --- |
| 0 | 0 | ON | OFF | ON |
| 0 | 1 | ON | ON | OFF |
| 1 | X | OFF | OFF | OFF |

"the isolated outputs are all individual switches so must always have both the + and - pins
connected with switch polarity observed" (p. 5).

### 4.4 Driving the MK100's run input — needs re-planning, not reuse

The MK100's digital inputs are **not** dry-contact-at-5-V inputs:

> `X1`–`X5`: "Optical coupling isolation, compatible bipolar input. Input impedance: 2.4 kΩ.
> **Voltage range when level input: 9V~30V**" (MK100 series manual, p. 10; same text in the CNC
> simple manual, p. 3).

So the SPINX1A `CW` output must switch 24 V, not 5 V — i.e. put the SPINX1A `CW+`/`CW-` pair in
series between the VFD's `24V` terminal and `X1`, observing polarity. At 24 V across a 2.4 kΩ input
the loop current is ~10 mA, which is **at the SPINX1A's conservative 10 mA table limit**. Measure
it, or interpose a small relay, before committing. *(Confidence: High on the VFD input spec, Medium
on the 10 mA sufficiency.)*

The `SEL` terminal is the external/internal 24 V selector. The MK100 series manual's fault table
refers to "the wire jumper between SEL and +24V" and tells you to check it when the drive will not
run (p. 93-ish, fault section), which identifies the shorting bar visible in
[terminal-labels.jpeg](photos/vfd/terminal-labels.jpeg) as selecting the **internal** 24 V supply.
**Leave it alone** unless deliberately moving to an external supply. *(Confidence: Medium — the
manual names the jumper but never gives a positions table.)*

---

## 5. Stepper drives and motors

The FYDM504T-YHY has no manufacturer datasheet reachable online. The strongest sources found are
reseller listings for the same base model, and they disagree in places.

| Spec | Value | Source | Confidence |
| --- | --- | --- | --- |
| Supply | DC 24–50 V / AC 20–40 V; "input voltage should not exceed DC50V/AC40V" | [Alibaba FYDM504T listing](https://www.alibaba.com/product-detail/2-Phase-Digital-Stepper-Motor-Driver_1600070838237.html) | Medium |
| Phase current | 1.0–4.5 A, 8 DIP-selectable steps | same | Medium |
| Microstepping | up to 256 | same | Medium |
| Pulse input | low 0–0.5 V, high 4–5 V, pulse width > 2.5 µs, **input resistance 220 Ω** | [ATO digital stepper driver listing](https://www.ato.com/digital-stepper-motor-driver-dc-24v-50v) | Medium |
| Max pulse rate | 200–250 kpps (sources disagree) | both of the above | Low |
| Motor | 2-phase hybrid, 1.8°, 8-lead; FY56EL300 family quoted as 12–48 V, < 5 A | [FY56EL300 listing](https://dynamic.me/stepper-motor-nema-23-knob-fy-56EL300) | Low |

**Variant warning.** XFOYO's own pages describe `FYDM504T-APT`/`-APC`/`-APP` as *potentiometer or
I/O controlled* drives in which `PUL+` is "Connect to potentiometer signal"
([XFOYO 2-phase IO series](https://www.xfoyomotor.com/stepper-driver/2-phase-stepper-driver/2-phase-stepper-driver-io-series.html)).
The installed suffix is `-YHY`, and the OEM board wires it with `X-P`/`X-D`/`+5V` (§2.1), so the
installed units are unambiguously the **step/direction variant**. But do not import timing figures
from the `-AP*` pages. *(Confidence: High that these are step/dir drives; Low on the exact timing
numbers.)*

### Consequences for the retrofit

1. **The 250 kpps ceiling constrains microstepping.** This is the only axis-side number that could
   bite. At 1.8°/step and, say, a 4 mm/rev lead screw, 16× microstepping is 16 000 steps/rev =
   4000 steps/mm; 3000 mm/min would need 200 kpps — at the edge. Confirm the screw lead and the
   DIP setting before choosing a microstep value. The 7I95T itself is not the limit (10 MHz).
2. **DIP switch positions are not readable from the photographs.** [driver-dip-switches.jpeg](photos/steppers/driver-dip-switches.jpeg)
   shows all three 8-way banks clearly enough to see that the three drives are **not** set
   identically, but not reliably enough to transcribe which switches are down. This must be read off
   the machine. It determines both phase current and steps/mm. *(Confidence: High that they differ;
   the audit deliberately does not guess the positions.)*
3. **No enable line is wired today.** The OEM board provides only pulse, dir and +5 V per axis
   (§2.1), so `ENA±` on each drive is unconnected and the drives are permanently energised. If
   LinuxCNC-controlled drive inhibit is wanted (recommended, §8), three new wires and three 7I95T
   outputs are needed.
4. **Step polarity.** Which edge the FYDM504T latches on is undocumented in the sources found.
   `stepgen` `.stepinvert`/`steplen`/`dirsetup` will need to be found empirically. *(Low.)*

---

## 6. Firmware: hardware PWM while keeping the step generators

This was the project's open question. **It is answered, and favourably.**

### 6.1 7I95 firmware is not 7I95T firmware

The 7I95T uses an **Efinix Trion T20F256C4** (7I95T manual p. 18), whereas the 7I95 uses a Xilinx
part. They ship as separate downloads with different file extensions:

- `http://www.mesanet.com/software/parallel/7i95.zip` — `.bit` files (7I95, Xilinx).
- `http://www.mesanet.com/software/parallel/7i95t.zip` — `.bin` files **plus a `.pin` pinout dump
  for every configuration** (7I95T, Efinix). Fetched and inspected 2026-12-14.

**Use only `7i95t.zip`.** *(Confidence: High.)*

### 6.2 Configurations available for the 7I95T

From the `.pin` files inside `7i95t.zip`. Each `.pin` is Mesa's own generated pinout, so these are
authoritative, not inferred.

| Config | StepGens on pins | PWM | Suitable here? |
| --- | --- | --- | --- |
| `7i95t_d` (default) | 6 | 0 | No PWM for the spindle. |
| **`7i95t_1pwmd`** | **5** | **1 (PWM + Dir)** | **Yes — the recommended config.** |
| `7i95t_2pwm_1pkt` | 4 | 2 | Viable; costs a step generator for a second PWM that is not needed. |
| `7i95t_pwmd` | **0** | 6 | No. All six channels become PWM/dir. |
| `7i95t_tpwmd` | 0 | 3-phase PWM | No. For BLDC/servo amps. |
| `7i95t_5abobd` | 11 | 1 | Only with a 5-axis DB25 breakout on P1. |
| `7i95t_7i76d`, `7i95t_7i77d`, `7i95t_7i78d`, `7i95t_7i74d`, `7i95t_7i85sd`, `7i95t_7i89_fcd` | — | — | For specific Mesa daughtercards. |
| `7i95t_sdid`, `7i95t_sdid_1pkt`, `7i95t_xymodd`, `7i95t_6ppst`, `7i95t_1v3pkt`, `7i95t_1pktv2d` | — | — | Special-purpose. |

### 6.3 `7i95t_1pwmd` pinout, verbatim from `7i95t_1pwmd.pin`

```
TB3-2,3    I/O  0   StepGen 0  Step      (Out)      X
TB3-4,5    I/O  1   StepGen 0  Dir       (Out)
TB3-8,9    I/O  2   StepGen 1  Step      (Out)      Y
TB3-10,11  I/O  3   StepGen 1  Dir       (Out)
TB3-14,15  I/O  4   StepGen 2  Step      (Out)      Z
TB3-16,17  I/O  5   StepGen 2  Dir       (Out)
TB3-20,21  I/O  6   StepGen 3  Step      (Out)      spare (A / slaved axis)
TB3-22,23  I/O  7   StepGen 3  Dir       (Out)
TB4-2,3    I/O  8   StepGen 4  Step      (Out)      spare
TB4-4,5    I/O  9   StepGen 4  Dir       (Out)
TB4-8,9    I/O 10   PWM 0      PWM       (Out)      -> SPINX1A TB1-3 PWM
TB4-10,11  I/O 11   PWM 0      Dir       (Out)      -> SPINX1A TB1-5 DIR
TB5-13,14  I/O 34   SSR 0      Out-00    (Out)      isolated outputs 0..5
 ...                                                 (TB5-15..24 = Out-01..05)
P1-01..25  I/O 41..57  IOPort  None                 17 free GPIO (3.3 V)
```

Module counts reported by the same file: 6 MuxedQCount (encoders), **1 PWM**, 6 StepGen declared,
1 SSR, 1 InMux, 1 SSerial, 1 DPLL, 1 WatchDog.

**Three observations that matter:**

1. **Five usable step generators, one hardware PWM.** The project needs three. Two spares remain
   for a 4th axis or a slaved gantry. The requirement is comfortably met. *(High.)*
2. **The PWM appears on TB4 pins 8–11 — the physical step/dir-5 position.** That means it comes out
   of the same buffered **5 V differential driver** as the step outputs, not through the 3.3 V P1
   expansion port. This is the ideal outcome: the SPINX1A's TTL inputs with their 220/330 Ω
   termination get a proper 5 V, 24 mA drive. Wire `TB4-8` or `TB4-9` (one side of the pair) to
   SPINX1A `TB1-3`, and `TB4-10`/`TB4-11` to `TB1-5`. *(High.)*
3. **The config declares 6 StepGen instances but only 5 have pins.** `hm2_eth` will report six;
   stepgen 5 has no output. Set `num_stepgens` to what is actually used and do not be alarmed by
   the count.

### 6.4 The one thing this firmware does *not* give you

`7i95t_1pwmd` assigns **no pin to a SPINX1A ENABLE line**. ENABLE is active-low at the SPINX1A and
gates both the analog output and the CW/CCW outputs — it is the spindle's software kill. Options:

| Option | Assessment |
| --- | --- |
| A free P1 GPIO (I/O 41–57) | Works electrically: the SPINX1A input is ground-referred TTL, and 3.3 V CMOS clears its threshold. **But** check W17: the power-up/watchdog state must leave ENABLE *high* (disabled). With W17 down (pull-down) a watchdog bite would assert ENABLE and leave the analog output live. Set W17 **up**, or invert in hardware. |
| A TB5 isolated SSR output | Cleanest for safety — a genuine floating switch pulling ENABLE to GND, driven by `hm2_...ssr.00.out-00`. Costs one of six outputs. Note the SSR bank's own power-up state still needs checking. |
| Tie ENABLE permanently low | Simplest, and acceptable *only* if spindle stop is guaranteed by the VFD run contact and by hardware E-stop. Not recommended as the only path. |

This is a real design decision, not a detail. *(Confidence: High that the firmware omits it; Medium
on the recommendation.)*

---

## 7. VFD compatibility and the parameters that will need changing

Sources: [MK100 series user manual](https://alexautomation-eg.com/wp-content/uploads/2025/09/MK100-Series-Manual.pdf)
and [MK100 "special frequency inverter for high speed spindle motor" simple manual](https://cncdrive.com/downloads/MK100_manual.pdf),
both fetched 2026-12-14. **Neither lists a `1S` (110 V) model** — the CNC manual's selection table
covers only `2S` (220 V single-phase) and `4T` (400 V three-phase) types. The installed drive is
`MK100-1S2.2G-DK`. The control board and parameter set appear to be shared across the series, but
**ratings and any 110 V-specific behaviour are unconfirmed**. *(Confidence: Medium for the
parameter set, Low for anything rating-dependent.)*

| Parameter | Role | Value for this retrofit | Confidence |
| --- | --- | --- | --- |
| `P0-02` | Command source | `1` = terminal control (currently `0` = panel, factory default) | Medium |
| `P0-03` | Main frequency source X | `2` = AI1 (factory default is `1`, digital setting) | Medium |
| `P0-10` | Maximum frequency | 50.00–600.00 Hz, default 50.00. A 24 000 rpm spindle needs **400 Hz** | Medium |
| `P0-12` | Upper limit frequency | match `P0-10` | Medium |
| `P4-00` | X1 terminal function | `1` = forward run (FWD) — already the factory default | Medium |
| `P4-01` | X2 terminal function | `2` = reverse run (REV), factory default. Leave unwired unless reverse is wanted | Medium |
| `P4-13`/`P4-15` | AI curve 1 min/max input | 0.00 V / 10.00 V — the SPINX1A's span | Medium |
| `P4-14`/`P4-16` | AI curve 1 min/max output | 0.0 % / 100.0 % | Medium |
| `P4-17` | AI1 filter time | default 0.10 s; raise if the PWM ripple shows up as speed wander | Medium |
| `P0-01` | Motor control mode | `2` = V/F is the factory default and the right choice for a high-speed spindle | Medium |
| CN4 jumper | AI1 voltage/current mode | **must be V (0–10 V)**, which is the factory position | Medium |

**The spindle's actual rated frequency, pole count and base voltage are unknown.** No spindle
nameplate photo exists in the repository. 400 Hz / 24 000 rpm is the common 2.2 kW case and the
drive's 0–600 Hz output allows it, but this is an assumption (§8, Q4).

**Backing up the existing parameters is critical and there is no painless route.** The MK100's
keypad is a 4-digit display; reading out several hundred parameters by hand is the only option
unless the `+485-` RS-485 port is used with a Modbus tool. Do this *before* changing `P0-02`.
*(Confidence: High that it matters; Medium that no easier path exists.)*

---

## 8. Additional hardware likely required

| # | Item | Why | Confidence it is needed |
| --- | --- | --- | --- |
| 1 | **Regulated 5 V DC supply, ≥1.5 A** | 7I95T up to 500 mA + SPINX1A ~50 mA + `+5VP` field loads (drive optos ~16 mA × 6) + encoder. §3.2. | High |
| 2 | **24 V DC supply, ~1 A** | Field power for the 7I95T's isolated inputs (limits, home, E-stop status) and outputs. Borrowing the VFD's 24 V works but compromises isolation. §3.3. | Medium-High |
| 3 | ~~E-stop contactor or safety relay, plus a hardware chain~~ **Already present.** | A hardware E-stop exists and is integrated on this machine (owner, 2026-12-14). **Not a purchase.** What remains is verification, not installation — see §10 Q9. Neither Mesa board provides a safety function, so the existing chain is what keeps the Mesa warnings about P1 power-up state (p. 24) and unprotected SSR outputs (p. 17) from mattering. | n/a |
| 4 | **Dedicated Ethernet NIC** on the LinuxCNC PC | Standard `hm2_eth` practice. Not stated in the Mesa manual; not verified against the PC. | Medium |
| 5 | **2–5 A fuse in the TB5 output supply** | Mesa's explicit instruction (p. 17). | High |
| 6 | Shielded cable for the SPINX1A → VFD analog run, and a short, separated route | 22 kΩ input, 10 mA reference rail, 2.2 kW drive in the same enclosure. | Medium |
| 7 | 3× wire for drive `ENA±` | Only if software drive inhibit is wanted. §5.3. | Medium |
| 8 | Spindle encoder / index sensor | Only if rigid tapping or spindle-synchronised motion is wanted. The 7I95T has six encoder inputs free; nothing is installed today. | Low (scope-dependent) |

---

## 9. Integration risks

| # | Risk | Severity | Mitigation | Confidence |
| --- | --- | --- | --- | --- |
| R1 | **Watchdog/power-up state of the SPINX1A ENABLE line leaves the spindle commanded on.** W17 defaults and SSR power-up states are not verified. | High | Choose the ENABLE source deliberately (§6.4); verify by measurement that killing LinuxCNC drops the analog output to 0 V and opens the run contact. The existing hardware E-stop chain is the backstop; confirm it still drops the spindle once the VFD is on terminal control (§10 Q9). | High that the risk is real |
| R2 | **VFD parameters lost before being backed up.** The working Mach3-era configuration is the only record of this spindle's tuning. | High | Transcribe every non-default parameter, or dump via RS-485, before touching `P0-02`. | High |
| R3 | **SPINX1A isolated output current margin into the MK100 X1 input.** ~10 mA needed; manual says 50 mA in prose and 10 mA in the table. | Medium | Measure; or interpose a small 24 V relay. | High |
| R4 | **Drive pulse-rate ceiling (200–250 kpps) vs. chosen microstepping.** | Medium | Pick microstepping after the screw lead is measured; verify no lost steps at rapid feed. | Medium |
| R5 | **VFD is 110 V single-phase, 20 A.** Any assumption that this is a 220 V machine — in wiring, in a replacement drive, or in the supply circuit — is wrong. | Medium | Treat §2 as the record. Confirm the branch circuit is rated for it. | High |
| R6 | **Noise coupling from a 2.2 kW VFD into 5 V TTL and a 22 kΩ analog input**, in one cabinet, with the 7I95T's frame-ground pin possibly unbonded. | Medium | Bond the 7I95T's top-left mounting hole to earth (p. 6); separate the analog run; follow the OEM manual's own filtering/grounding advice (3040 manual p. 19). | Medium |
| R7 | **The three drives are set differently** ([driver-dip-switches.jpeg](photos/steppers/driver-dip-switches.jpeg)) and axis assignment is unrecorded. Deriving steps/mm from the wrong drive gives a wrong, plausible-looking number. | Medium | Read each bank with power isolated and label it to its axis at the same time. | High |
| R8 | **The `-YHY` suffix is undocumented.** All drive figures here are from the base model or a reseller. | Low-Medium | Treat §5 as provisional; measure pulse thresholds if anything behaves oddly. | High |
| R9 | **Mesa's own manual is internally inconsistent** (W18/W23 on p. 3; SPINX1A 50 mA vs 10 mA). | Low | Verify against board silkscreen; design to the conservative figure. | High |
| R10 | Codex is drafting the master plan concurrently. This audit was written against commit `61990f8` and does not modify the plan, README or any config. | Low | Reconcile before either is treated as settled. | High |

---

## 10. Unresolved questions

Ordered by what blocks the most downstream work.

1. **What 5 V and DC supplies are in the cabinet today?** No photograph shows the power supply. The
   drives need 24–50 V; the 7I95T needs a clean 5 V. Until this is known, item 1 in §8 is a
   probability, not a fact. *(Blocks: the whole power plan.)*
2. **Which drive is which axis, and what is each DIP bank set to?** Determines phase current and
   steps/mm. Not derivable from the photographs. *(Blocks: scale, tuning, commissioning.)*
3. **What is the screw lead, and what travel does each axis have?** The OEM manual's "320
   steps/unit" is a vendor example, not an as-built value (machine-baseline.md). *(Blocks: scale,
   soft limits, and the §9-R4 microstep decision.)*
4. **What is on the spindle nameplate?** Rated frequency, voltage, poles, max rpm. Needed for
   `P0-10` and for not over-speeding the spindle. A photograph would settle it.
5. **How are the limit/home switches wired?** NO or NC, how many, what common, and what the OEM
   board's `O-1`…`O-4` terminals actually connect to. Determines the 7I95T input commons (§3.3) and
   whether NC-for-fail-safe rewiring is needed.
6. **Is the blue wire on VFD `X1` the run signal, and from where?** Probable but unverified.
7. **Does the LinuxCNC PC have a spare NIC, and what is its latency figure?** Unverified.
8. **Is reverse spindle rotation wanted?** If not, the SPINX1A `CCW` output and VFD `X2` stay
   unwired and `PWM 0 Dir` can be ignored — simplifying the design.
9. **How is the existing hardware E-stop wired, and does it survive the retrofit?** A hardware
    E-stop chain exists and is integrated (owner, 2026-12-14); photographs are to follow. Three
    things need checking against it rather than designing from scratch: (a) what it actually
    interrupts today — mains, the drives' DC supply, the VFD run contact, or some combination;
    (b) whether it still stops the spindle once `P0-02` moves the VFD to terminal control, since a
    chain that worked by opening a Mach3-era run signal may interact differently with the SPINX1A
    `CW` loop; and (c) whether a spare contact can feed a 7I95T isolated input so LinuxCNC *knows*
    it has been hit, rather than only being stopped by it. *(Blocks: nothing immediately —
    but it must be settled before first spindle rotation under LinuxCNC.)*
10. **Was the `10V` rail ever loaded by a real potentiometer?** If the panel pot was removed, the
   10 mA budget is entirely available; if a pot is still in circuit somewhere, it is not.

---

## 11. Sources

**OEM / manufacturer documents (fetched 2026-12-14)**

- Mesa Electronics, *7I95T Manual V1.2* — <http://www.mesanet.com/pdf/parallel/7i95tman.pdf>
- Mesa Electronics, *SPINX1A Manual V1.1* — <http://www.mesanet.com/pdf/adapter/spinx1aman.pdf>
- Mesa Electronics, 7I95T firmware archive — <http://www.mesanet.com/software/parallel/7i95t.zip>
  (`.bin` + `.pin` for `7i95t_d`, `7i95t_1pwmd`, `7i95t_2pwm_1pkt`, `7i95t_pwmd`, `7i95t_tpwmd`,
  `7i95t_5abobd`, `7i95t_sdid`, `7i95t_sdid_1pkt`, `7i95t_xymodd`, `7i95t_6ppst`, `7i95t_1v3pkt`,
  `7i95t_1pktv2d`, `7i95t_7i74d`, `7i95t_7i76d`, `7i95t_7i77d`, `7i95t_7i78d`, `7i95t_7i85sd`,
  `7i95t_7i89_fcd`, `7i95t_16m_fallback`)
- Mesa Electronics, 7I95 (non-T) firmware archive — <http://www.mesanet.com/software/parallel/7i95.zip>
  (inspected only to establish that it is a different, Xilinx-targeted set)
- *MK100 Frequency converter User Manual* — <https://alexautomation-eg.com/wp-content/uploads/2025/09/MK100-Series-Manual.pdf>
- *MK100 Special Frequency Inverter for High Speed Spindle Motor — Simple manual* — <https://cncdrive.com/downloads/MK100_manual.pdf>

**Reseller / secondary sources (lower confidence, used only where no OEM document exists)**

- FYDM504T listing, Alibaba — <https://www.alibaba.com/product-detail/2-Phase-Digital-Stepper-Motor-Driver_1600070838237.html>
- Digital stepper driver DC 24–50 V, ATO — <https://www.ato.com/digital-stepper-motor-driver-dc-24v-50v>
- XFOYO 2-phase stepper driver, IO series — <https://www.xfoyomotor.com/stepper-driver/2-phase-stepper-driver/2-phase-stepper-driver-io-series.html>
- FY56EL300 listing — <https://dynamic.me/stepper-motor-nema-23-knob-fy-56EL300>

**In-repository evidence**

- [Hardware photograph index](photos/README.md) — all ten photographs were examined directly for
  this audit, not read from the index's captions.
- [docs/machine-baseline.md](../machine-baseline.md), [docs/3040-mach3-oem-manual.md](../3040-mach3-oem-manual.md)
