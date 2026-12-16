# Control cabinet architecture · review K

[XYZ closed-loop design and HAL](linear-scales.md)

**Concept for review.** This is a functional block diagram. It does not specify conductor sizes, protective devices, voltages, pin polarity or approved wiring. The [master register](io-register.md) owns proposed signal IDs. The [roadmap](../../PROJECT_PLAN.md#control-cabinet-drawing-set) owns acceptance criteria.

```mermaid
flowchart LR
  Inlet["120 VAC / protection review"] --> EMI["EMI1"] --> XAC["XAC filtered L and N"]
  XAC --> PS1["PS1 5 V"]
  XAC --> PS2["PS2 field 24 V"]
  XAC --> PS3["PS3 drive supply TBD"]
  XAC -.->|Voltage hold| VFD
  PS1 -->|Dedicated| MC
  PS1 --> X5["X5 accessories"] --> Spin
  X5 --> Wheels["Three wheel supplies"]
  PS2 --> X24A["X24A limits and homes"]
  PS2 --> X24B["X24B status and buttons"]
  PS3 -.-> XDRV["XDRV"] -.-> Drives
  PC["LinuxCNC PC and custom GUI"] <-->|Dedicated Ethernet| MC["7I95T"]
  MC <-->|Smart Serial candidate| Panel["7I73 • XYZ handwheels and knobs"]
  Buttons["Start and Pause"] -->|I10 and I11| MC
  Sensors["Positive limits shared with home and optional metrology"] -->|I01 I03 I05 I12 I13| MC
  MC -->|M01–M06| Drives["XYZ drives"]
  Drives --> Motors["XYZ motors"] --> Travel["Actual axis travel"]
  Travel --> Scales["LSX / LSY / LSZ"]
  MC -->|TB1 5 V and return| Scales
  Scales -->|TB1 quadrature 0 to 2| MC
  MC -->|S01–S02 and O00| Spin["SPINX1A"]
  Spin -->|Reference and run interface| VFD["Existing VFD"]
  VFD --> Spindle["Spindle"]
  Loads["Manual spindle and machining pumps"]
  Stop["Independent stop and restart controls"] -->|Inhibit design pending| Drives
  Stop -->|Inhibit design pending| VFD
  Stop -.->|I09 status only| MC
```

[Download editable E00–E07 concepts](cabinet.drawio) and open in diagrams.net. Read alongside the [survey](survey.md) and [BOM and load schedule](bom-loads.md). These functional sketches precede circuit schematics.

[Power allocation and separate protective earth](schematics/power.md) · All mains and drive branches remain on hold.

## Drawing package and field survey

| Sheet | Scope and register links | Evidence needed before drawing release |
| --- | --- | --- |
| E00 | Enclosure and operator station | Record usable dimensions, clearance, ventilation, cable entry, panel reach and service space. Locate noisy equipment away from feedback and analog routes. |
| E01 | Incoming power and protective bonding | Document actual service, disconnect, protection, VFD plate and available motor documentation, bonding points and existing distribution. Obtain qualified review. |
| E02 | DC distribution | Inventory each supply, load, return and isolation boundary. Budget controller, panel, handwheels, interfaces and sensors including startup demand. Verify cable power capacity. |
| E03 | Independent stop and restart, I09/I17 | Establish safe response for each hazard, including Z drop and spindle coast. Document feedback and deliberate reset. Software enables are operational controls only. |
| E04 | Drives, M01–M06, O01–O03, I16 | Trace motors to axes and drive labels. Record switches, input common, existing inhibit and any fault outputs. Do not assume three separate enables are available or necessary. |
| E05 | Spindle, S01–S02, O00, I14 | Record VFD settings, reference loading, run circuit, cooling sequence and fault contacts. Verify SPINX1A current margin and loss-of-command behavior. |
| E06 | Field panel and sensing, I00–I08, I10–I13, P00–P06 | Record contact topology, knob encoding, panel power, manual pump provisions and two independent measurement provisions. Keep manual setup available. |
| E07 | Terminal, cable and purchasing schedules | Cross-reference every register ID with terminal and conductor IDs. Include spares, removals, retained hardware and drawing revision. |

## Negative travel

The F06 survey confirms no negative-end switch on any axis. The incremental scales cannot establish absolute machine position at startup. Before homing, after lost position or with invalid feedback, give negative soft limits no protection credit. Hold ordinary travel until the reference is valid. Review wrong-way homing, stuck contacts, loss of counts and Z restraint independently before motion. After homing the negative boundary depends on the configured soft limit and valid position. Record usable travel and stopping clearance separately for each axis. No physical protection at that end has been demonstrated.

## Decisions before purchases

| Item | Working decision | Release condition |
| --- | --- | --- |
| 7I95T, SPINX1A and spare 7I73 | Owner-supplied | Confirm revisions and simultaneous PWM, XYZ and Smart Serial availability. |
| Existing drives, VFD, motors and pumps | Retain provisionally | Verify ratings and behavior. The local Mach3 installation never commissioned this mill. |
| Isolated outputs | Four reserved, O04 and O05 free | Determine whether individual drive enables are needed. Budget additional interfaces if the fault design or load schedule requires them. |
| DC supplies and switching interfaces | Hold purchase | Compile measured load schedule and compare with verified ratings. Resolve VFD run current margin. |
| Panel hardware | Prototype before ordering | Check wheel clearance, signal levels, selector codes, override range and detent feel. |
| [WP500 and AURSNICO setter](measurement-inputs.md) | Purchased, interfaces on HOLD | Manual offsets remain available without either device. |
| LSX, LSY and LSZ | Required for MVP | Qualify all three position loops before cutting. No pulse-only fallback. |

## Fault review agenda

Use the [Review K walkthrough](fault-review.md) for event IDs, detection limits, response evidence and restart conditions.

- **Cold start or restored power** — verify default inhibit, no replay of wheel counts or held Start, and deliberate restart.
- **GUI, host or Ethernet loss** — define and prove the response for each fault separately. Test the independent stop path without relying on the GUI.
- **Panel loss** — invalidate jog commands and stale overrides. Define the supervised response during a cut before acceptance.
- **VFD trip or loss of cooling** — define stop, alarm and cooling run-on requirements from the actual hardware.
- **Probe fault** — reject invalid inputs and preserve offsets. Keep an absent optional device distinguishable from a failed active device.

The owner handles physical cabinet fabrication and placement. Codex owns electrical selection, circuit documentation and interface tracing. See [panel details](panel-bom.md) and [firmware review](firmware.md). See [the proposed circuit drawings](schematics/README.md). Keep verified as-built drawings separate.
