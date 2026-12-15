# Preliminary BOM and load schedule · A

Existing hardware E-stop reported by owner. Retain pending [E03 status and interruption survey](schematics/connections.md). No replacement ordered or assumed.

Quantities are planning counts. No purchase is authorized by this table. Cross-reference the [survey](survey.md) before assigning part numbers.

| Group | Qty | Disposition | Evidence needed |
| --- | ---: | --- | --- |
| 7I95T / SPINX1A / 7I73 | 1 each | Purchased / purchased / spare allocated | F07, firmware and cable power |
| Axis drives and motors | 3 pairs | Retain provisionally | F03–04, exact pulse and current ratings |
| VFD and spindle | 1 pair | Retain provisionally | F05, VFD variant, settings and independent spindle documentation if available |
| Spindle pump and tool coolant pump | 1 each | Manual spindle pump and LinuxCNC machining pump | F05, individual load and switching ratings |
| PC, dedicated NIC, Ethernet and panel link | 1 set | Inventory first | F07, real-time test and physical route |
| Start / Pause buttons, MPG wheels | 2 / 3 | Specify after mockup | F08, contact and encoder compatibility |
| Feed / spindle pots, rapid / jog selectors | 2 / 2 | Prototype | Analog range, coding and detents |
| Logic and field supplies | TBD | Hold | F02, demand and derating below |
| Isolation, switching, stop and protective devices | TBD | Qualified design review | Fault study, load type, protection and Z behavior |
| Terminals, enclosure fittings, shields and labels | TBD | Take off from E07 | F01, endpoint and spare schedule |
| Work probe / tool setter | 1 each optional | Reserve only | Separate interfaces and mounting clearance |
| Added axis feedback | 0 initially | Defer | Baseline cutting performance |

## Mean Well DIN rail candidates

Use Mean Well DIN rail models for any new supplies. [HDR-30 series data sheet](https://www.meanwell.com/Upload/PDF/HDR-30/HDR-30-SPEC.PDF). These are alternatives to missing or unsuitable rails. No order released.

| ID | Qty | Model | Rated output | Sizing disposition |
| --- | --- | --- | --- | --- |
| PS1 | 0–1 | HDR-30-5 | 5 V, 3 A, 15 W | 2.30 A gross remainder after 0.70 A boards. With a proposed 20% planning reserve, external allowance is 1.70 A before derating and branch limits. |
| PS2 | 0–1 | HDR-30-24 | 24 V, 1.5 A, 36 W | 1.20 A planning allowance at the same reserve. Confirm sensors, coils, transient loads and field commons before selection. |

Keep the drive supply separate pending inventory. Do not apply the field supply assumption to the motors. See the [operator BOM and endpoint schedule](panel-bom.md).

## Supply worksheet

| Domain | Load | Published allowance | Source or action |
| --- | --- | ---: | --- |
| 5 V | 7I95T without external load | 500 mA | [Mesa electrical specifications](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) |
| 5 V | 7I73 without external load | 150 mA | [Mesa electrical specifications](https://www.mesanet.com/pdf/parallel/7i73man.pdf) |
| 5 V | SPINX1A logic | 50 mA | [Mesa electrical specifications](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf) |
| 5 V | Board subtotal | **700 mA / 3.5 W** | Excludes every external load. Count the panel board once if powered through the controller. |
| Panel | Three MPGs, lamps, knobs and cable drop | Unknown | Capture rated current and supply domain for each. Check link protection and voltage at the panel independently. |
| VFD reference | SPINX1A analog side | 3 mA plus other loads | Separate from logic. Verify available reference current and other consumers. |
| Field DC | Contacts, sensors, interface coils, feedback | Unknown | Check which rail exists, simultaneous load and transients. |
| Drive DC | XYZ drives | Unknown | Document existing supply and duty before changing it. |
| AC | VFD, pumps, PC and supply inputs | Unknown | Use actual input plates and startup requirements. Do not size from spindle output power. |

For each rail record continuous total, peak duration, simultaneous peak, usable capacity after derating, cable loss and residual margin. Unknown values block selection. Do not add currents across unlike voltages.

## Output capacity decision

Spindle cooling is manual. O04 is spare. Keep O00 spindle enable and O05 machining coolant separate. Include K3 control current in the appropriate supply budget once selected. Reserve O01–O03 until F03 and the stop review show which operational enables are actually needed.

| Verified need | Used / six | Free | Decision |
| --- | --- | --- | --- |
| Three independent drive enables | 5 | 1 | Fits initial scope. No extra output purchase solely for spare capacity. |
| One common operational enable approved by review | 3 | 3 | Release two reservations only after verifying electrical loading and fault behavior. |
| No software-controlled drive enable required | 2 | 4 | Release three only after independent inhibit is proven. |
| More than six mandatory functions | Over capacity | 0 | Review compatible expansion before committing terminals. |

Default to the first case. Do not combine signals to gain capacity. No operational output replaces independent hazard controls. Hold direct VFD run switching until current margin is demonstrated.

[Additional supply candidates and X5/X24 sizing](panel-selections.md#e02-supply-and-distribution-allowances)

## K3 machining coolant relay candidate

Evaluate an **Omron G2R-1-SND(S) DC24** with **P2RF-05-E** DIN socket. Single changeover contact, 24 VDC coil, LED and built-in suppression diode. Confirm the exact variant and polarity from the [Omron data sheet](https://www.ia.omron.com/data_pdf/cat/g2r-_-s_%28s%29_ds_e_2_11_csm1049028.pdf). Reserve 30 mA provisionally for the relay on the field supply. Recalculate for the purchased assembly.

The [7I95T isolated outputs](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) require inductive suppression and correct polarity. Review branch protection separately. The relay coil is the proposed control load. Keep O05 and AC7 on HOLD until the socket diagram, pump AC/DC voltage, running and starting current, fluid compatibility and documented motor switching rating are checked. A resistive amp rating alone is insufficient. Use a motor-rated contactor if needed.
