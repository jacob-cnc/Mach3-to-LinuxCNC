# E06B K | Purchased measurement instruments

Jacob reported both purchases on 16 December 2026. The [work probe](https://www.amazon.com/dp/B0FWX6XD7Y) is the XUNKUANER WP500. The [setter](https://www.amazon.com/dp/B0DNFYZVB1) is the AURSNICO four-wire NC model. Evidence is the supplied listing captures, WP500 lead diagram and [setter instructions, pages 1 and 2](https://drive.google.com/file/d/1joFGnejX4YThCLqpy5Q9VL8odokiMOEr/view). Match the delivered hardware before accepting these assignments. Seller accuracy claims and example machine parameters are excluded from calibration.

**HOLD for electrical review.** [E06B sheet 11](schematics/qet/3040-Review-K.pdf#page=11) and the [device legend](schematics/legend.md#field) describe proposed interfaces. Select [I12](schematics/overhead/3040-Overhead.html#signal=I12) or [I13](schematics/overhead/3040-Overhead.html#signal=I13) in a local browser. Orange dashes trace logical destinations across an unresolved interface. They are not through wires.

## Six independent feed-through terminals

XPR numbers are proposed cabinet labels. Plug pin numbering is unknown. No bridges between terminals. Each device has its own cable and electrical domain.

| XPR | Instrument lead | Instrument side of interface | Controller side |
| --- | --- | --- | --- |
| 1 | WP500 red COM | IF12 isolated reference | No connection to Mesa common |
| 2 | WP500 black signal, marked NPN | IF12 sense, NO trigger | IF12 conditioned output to I12, A1 TB6.19 |
| 3 | Setter yellow | IF13 measurement A | IF13 conditioned output to I13, A1 TB6.20 |
| 4 | Setter green | IF13 measurement B | No direct connection to Mesa common |
| 5 | Setter red | Overtravel contact A | Individually parked, no assigned input |
| 6 | Setter black | Overtravel contact B | Individually parked, no assigned input |

**WP500.** The pictured CR2032 and 3 V marking identify the battery. The two-core output drawing shows trigger closure and labels black NPN. It gives no verified external voltage rating or proof of a floating contact. Do not apply 5 V or 24 V, connect the Type-C shaped output to USB, or treat red as a supply input. The advertised current below 50 mA does not establish permissible voltage. Obtain the wired output specification including polarity, required bias, leakage, off-state voltage and behavior with a depleted battery before selecting IF12. An open cable can resemble a clear NO probe. Require independent presence and functional verification.

**Setter.** Page 2 separates the yellow/green measurement circuit from red/black overtravel. The measurement symbol includes semiconductor and resistor markings. Preserve polarity as an open question. Verify both pairs, including whether the NC claim describes both circuits. Use the stricter working envelope on page 1, 0 to 24 V DC and below 20 mA, including supply tolerance. The separate 36 V maximum contact figure is not the design target. Review the manual's 10 mA resistive-load guidance and ground-side switching requirement with the actual interface. Overtravel needs an independent reviewed stop response before use. Do not combine it with measurement or credit the parked pair as protection.

## Field and software boundary

[7I95T manual](https://www.mesanet.com/pdf/parallel/7i95tman.pdf), TB6 and isolated input specifications, gives input magnitudes of 4 to 36 V and 4.7 to 5 kilohms. A 3 V source cannot meet that specified range. Reserve two independent isolated conditioners with field-side sourcing outputs sharing only C13 at TB6.21 on the field side. Target a 24 V nominal output relative to field 0 V. Leave supply branches, terminal numbers, current budget, thresholds, response time and fault supervision open until specific hardware is selected. Neither battery nor sensor return belongs on C13. The existing 96 proposed conductors exclude these HOLD paths.

The LIVE draft already reads IN12 as probe-work and IN13 as probe-tool. Keep WORK_PROBE and TOOL_SETTER at 0. Specify high on contact at both controller inputs. IF13 would translate an opening measurement loop to asserted, subject to actual circuit verification. Do not invert it again in HAL. A missing conditioner, broken wire or power loss must inhibit the cycle, never qualify as a valid hit. Require independent health evidence where the signal alone is ambiguous. Keep the devices separately selected, reject pre-trigger and wrong-device events, and preserve manual offsets.

Before release record model and plug orientation, interface data sheets, measured idle, trigger, release and fault states, independent overtravel response, mounting, clearance and bounded stopping travel. Verify the WP500 effective tip and length on a reference artifact and establish the fixed setter datum independently. The listed 3 mm ball is nominal. Resolve the listing's conflicting travel claims before planning a stroke. No automatic offset write or live motion is authorized by this drawing.
