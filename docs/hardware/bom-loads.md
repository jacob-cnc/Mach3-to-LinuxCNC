# Preliminary BOM and load schedule · A

Existing hardware E-stop reported by owner. Retain pending [E03 status and interruption survey](schematics/connections.md). No replacement ordered or assumed.

Quantities are planning counts. No purchase is authorized by this table. Cross-reference the [survey](survey.md) before assigning part numbers.

| Group | Qty | Disposition | Evidence needed |
| --- | ---: | --- | --- |
| 7I95T / SPINX1A / 7I73 | 1 each | Purchased / purchased / spare allocated | F07, firmware and cable power |
| Axis drives and motors | 3 pairs | Retain provisionally | F03–04, exact pulse and current ratings |
| MK100-1S2.2G-DK and GDZ-80-2.2B | 1 pair | Retain provisionally | [F05](../spindle-review.md#installed-hardware), supply compatibility and drive settings |
| Spindle pump and tool coolant pump | 1 each | Both independently manual | F05, individual load and switching ratings |
| PC, dedicated NIC, Ethernet and panel link | 1 set | Inventory first | F07, real-time test and physical route |
| Start / Pause buttons, MPG wheels | 2 / 3 | Specify after mockup | F08, contact and encoder compatibility |
| Feed / spindle pots, rapid / jog selectors | 2 / 2 | Prototype | Analog range, coding and detents |
| Logic and field supplies | TBD | Hold | F02, demand and derating below |
| Isolation, switching, stop and protective devices | TBD | Qualified design review | Fault study, load type, protection and Z behavior |
| Terminals, enclosure fittings, shields and labels | TBD | Take off from E07 | F01, endpoint and spare schedule |
| WP500 work probe / AURSNICO setter | 1 each purchased | Retain pending qualification | [F06 measurement interfaces](measurement-inputs.md) |
| XPR / IF12 / IF13 | 6 isolated feed-through positions / 2 conditioners | Investigate | Include terminal covers and markers. Conditioner supply, fuse and load TBD before PS2 sign-off |
| [LSX / LSY / LSZ](linear-scales.md) | 3 | Two on hand, third ordered | F09, identify each head and match stroke to travel before assigning axes |
| DE9 mating harnesses | 3 sets | Inventory connectors, backshells and strain relief | F09, confirm gender and pin numbering for each scale against E04B |

The $93 listing applies to the ordered 400 mm variant only. No additional scale purchase is planned. Keep the three harness sets unpriced until surveyed. Each carries four connections to A1 TB1, giving twelve terminations there and no additional X5 outlets.

## P1 exceptions and costs

The [wire end schedule](schematics/README.md#p32-wire-ends-and-access) ties the 96 proposed drawing conductors to equipment tags. C1-ADAPT reserves one unpriced interface set covering both shared terminal groups. It has no selected part or released terminal assignment.

The [exceptions ledger](exceptions.csv) maps every [legend](schematics/legend.md) heading to a provisional decision and review item. Additional host, motor and spindle IDs describe planning positions pending physical identification. C1–C3 are cable tags. Quantities count installed pieces or sets. A blank quantity or price is unresolved. Retain decisions still require the [survey](survey.md).

The following USD prices came from the owner's supplied listing screenshots. The source column uses listing IDs for priced candidates and survey IDs for other rows. See [panel selections](panel-selections.md) and [ribbon breakouts](panel-bom.md#ribbon-breakouts) for selection conditions.

| Group | Pack calculation | Reference cost |
|---|---|---:|
| Start and Pause | One two-button pack | $7.99 |
| XYZ handwheels | Three at $20.76 | $62.28 |
| Six-position selectors | Two at $9.99 | $19.98 |
| XT1 and XT2 | One each at $19.99 and $17.99 | $37.98 |
| C2 and C3 | One two-pack each at $9.79 and $8.49 | $18.28 |
| **Priced subset** | **One spare ribbon of each size** | **$146.51** |

This subtotal assumes sourcing the entire priced subset before tax or shipping. It excludes 31 unpriced groups, including potentially retained parts. Confirm usable stock, current quotes and final selections before estimating remaining spend. The illustrative distribution block has no assigned price because its variant does not establish the required outgoing capacity. Both pumps remain manual.

Run `python -B tools/exception_review.py` to check legend coverage and duplicate tags and calculate pack counts, surplus and subtotal in cents. Update this table when quotes change.

## Protection hardware

[Selection worksheet](schematics/power.md#protection-schedule). Allow five inline DC fuse holders and four DIN rail AC branch breakers. Reserve space for a possible main breaker separately. Confirm ratings before ordering.

## Mean Well DIN rail candidates

See [Review G power distribution](schematics/power.md) for the six bus sets and model drawings. These are layout placeholders. No order released.

| ID | Qty | Candidate | Rated output | Allocation |
| --- | --- | --- | --- | --- |
| PS1 | 1 | HDR-60-5 | 5 V, 6.5 A | One pair to A1, one to X5. 4.50 A allowance after 20% reserve and board subtotal, before additional limits. |
| PS2 | 1 | HDR-60-24 | 24 V, 2.5 A | One pair each to X24A and X24B. 2 A total planning allowance before derating. The previous HDR-30-24 has only one pair. |
| PS3 | 0–1 | NDR-480-24 footprint | 24 V, 20 A candidate only | One pair to XDRV, other held spare. Confirm drive type, feeder capacity and terminal limits before selection. |

Keep the drive supply separate pending inventory. Do not apply the field supply assumption to the motors. See the [operator BOM and endpoint schedule](panel-bom.md).

## XYZ drive supply · AC2 survey

**Retain the existing drive supply if verified serviceable and compatible.** The [ChinaCNCzone steel 3040 specification](https://www.chinacnczone.com/en/powerful-cnc3040-desktop-small-cnc-machine-for-metal-engraving-milling-drilling_l391_p215.html) pairs an integrated 24 V, 350 W supply with a separate 2.2 kW spindle converter. That is 350 / 24 = 14.58 A capacity for the machine supply. It does not establish the actual three-axis draw, per-axis current or which other loads share the rail. The page lists inconsistent motor dimensions. Treat this as a model-family comparison only.

| Evidence | Decision |
| --- | --- |
| [Three drives](photos/steppers/driver-labels.jpeg) appear to be FYDM504T-YHY. [Switch banks](photos/steppers/driver-dip-switches.jpeg) differ. | No confirmed YHY input limits or current table. Do not substitute a related model's voltage range or change switch positions. |
| [One FOYO FY56EL300B-8P](photos/steppers/fy56el300b-8p-nameplate.png) shows model and lot but no current. | Confirm all motor plates, winding connections and drive peak versus RMS settings. Motor phase amps cannot simply be summed as DC input amps. See [stepper supply principles](https://www.geckodrive.com/support/power-supply-basics/). |
| E01 AC2 is unresolved. E04 5VP is for signal inputs. PS2 is the field supply. | Keep motor power separate from PS1 and PS2. No extra motor load in the 1.5 A field estimate. |

F02 first needs the installed drive PSU label showing output voltage, AC/DC, current and wattage, plus identification of its loads. F03/F04 need a readable drive side chart and axis mapping. Check simultaneous acceleration demand, deceleration overvoltage, supply protection behavior, input and temperature derating before replacing the supply.

If 24 VDC and the 350 W comparison are confirmed, a 15 A / 360 W unit matches nominal capacity. A [Mean Well NDR-480-24](https://www.meanwell.com/Upload/PDF/NDR-480/NDR-480-SPEC.PDF) is a 20 A DIN rail comparison option with 384 W at the project 80% planning limit before derating. Neither is approved for ordering. Do not infer a 350 W continuous load or increase drive voltage from this comparison.

## Supply worksheet

| Domain | Load | Published allowance | Source or action |
| --- | --- | ---: | --- |
| 5 V | 7I95T without external load | 500 mA | [Mesa electrical specifications](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) |
| 5 V | 7I73 without external load | 150 mA | [Mesa electrical specifications](https://www.mesanet.com/pdf/parallel/7i73man.pdf) |
| 5 V | SPINX1A logic | 50 mA | [Mesa electrical specifications](https://www.mesanet.com/pdf/adapter/spinx1aman.pdf) |
| 5 V | 3 × [linear scales](linear-scales.md) | Ix + Iy + Iz pending | A1 TB1 via F1. Include all three in branch and supply calculations. |
| 5 V | Board subtotal | **700 mA / 3.5 W** | Excludes every external load. Count the panel board once if powered through the controller. |
| Panel | Three MPGs, lamps, knobs and cable drop | Unknown | Capture rated current and supply domain for each. Check link protection and voltage at the panel independently. |
| VFD reference | SPINX1A analog side | 3 mA plus other loads | Separate from logic. Verify available reference current and other consumers. |
| Field DC | Contacts, sensors, interface coils, feedback | Unknown | Check which rail exists, simultaneous load and transients. |
| Drive DC | XYZ drives | Unknown | Document existing supply and duty before changing it. |
| AC | VFD, pumps, PC and supply inputs | VFD input appears 20 A, total unknown | Use actual input plates and startup requirements. Do not size from spindle output power. |

For each rail record continuous total, peak duration, simultaneous peak, usable capacity after derating, cable loss and residual margin. Unknown values block selection. Do not add currents across unlike voltages.

## Output capacity decision

Both pumps are manual. No relay or coil load is required. O04 and O05 are spare. Reserve O01–O03 until F03 and the stop review show which operational enables are actually needed.

| Verified need | Used / six | Free | Decision |
| --- | --- | --- | --- |
| Three independent drive enables | 4 | 2 | Fits initial scope. No extra output purchase solely for spare capacity. |
| One common operational enable approved by review | 2 | 4 | Release two reservations only after verifying electrical loading and fault behavior. |
| No software-controlled drive enable required | 1 | 5 | Release three only after independent inhibit is proven. |
| More than six mandatory functions | Over capacity | 0 | Review compatible expansion before committing terminals. |

Default to the first case. Do not combine signals to gain capacity. No operational output replaces independent hazard controls. Hold direct VFD run switching until current margin is demonstrated.

[Additional supply candidates and X5/X24 sizing](panel-selections.md#e02-supply-and-distribution-allowances)
