# Cabinet power distribution · Review G

[Native overview E00](qet/3040.qet) · [Terminal legend](legend.md) · [Connection schedule](connections.md)

The owner reports a 120 V cabinet inlet with EMI filtering. E00 shows the proposed topology. E01, E01B, E02 and E02B identify the actual review points. Device families, terminal locations, inlet protection order, feeder capacity, filter rating and wire sizes still require confirmation. **No mains or drive branch is released for construction.**

## Review H addition to F1

[Three scale readheads](../linear-scales.md) draw through A1 TB1. Add their combined peak current to the F1 load and subtract it from the remaining PS1 allowance. Review F1 and TB1 limits before release. No extra X5 positions.

## Spindle supply decision

Jacob accepts a separate spindle circuit if needed. E01 AC3 and AC3N show the shared-feed candidate only. Neither arrangement is approved. Keep XAC L04/N04 reserved pending VFD and feeder review. If split, retire both routes and leave that pair spare. Do not combine feeds. Redraw the independent supply, protection, isolation, bonding and source labels before construction. Require review of all energy sources and stop behavior with either supply absent or restored. See [OSHA isolation guidance](https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.333).

## Protection schedule

Five enclosed inline DC fuse holders are planned. F1 covers A1, F3 the X5 accessory feed, F2 the SPINX1A downstream of F3, and F4A and F4B the two 24 V field blocks. Verify the fuse and holder DC ratings, wire ampacity, clearing behavior with current-limited supplies, F2/F3 coordination and voltage drop at the board. No cartridge ratings are released. The drive bus is a separate decision even if it proves to be 24 V.

Reserve four DIN rail branch breaker positions and one possible main position. [Legend](legend.md#qf0). The AC symbols stay disconnected on E01 until reviewed. Terminal designations are functional only. QF0 does not by itself establish a suitable disconnect.

| DIN position | Circuit | Typical AC input at 115 V | Typical startup at 115 V | Selection |
| --- | --- | ---: | ---: | --- |
| QF0 | Cabinet inlet | Unknown | Unknown | Confirm feeder, upstream protection, inlet, filter, disconnect and total simultaneous load |
| QF1 | PS1 HDR-60-5 | 1.2 A series figure | 30 A | Confirm conductor size and time-current curve |
| QF2 | PS2 HDR-60-24 | 1.2 A series figure | 30 A | Confirm conductor size and time-current curve |
| QF3 | PS3 NDR-480-24 placeholder | 4.8 A | 20 A | Replace estimate with installed drive supply data |
| QF4 | MK100-1S2.2G-DK | No 115 V figure | Unknown | [Input plate](../../spindle-review.md#installed-hardware) appears 20 A at 100–110 V. Verify voltage tolerance and manufacturer protection requirements. |

The [HDR-60](https://www.meanwell.com/Upload/PDF/HDR-60/HDR-60-SPEC.PDF#page=2) and [NDR-480](https://www.meanwell.com/Upload/PDF/NDR-480/NDR-480-SPEC.PDF#page=2) figures sum to 7.2 A before the VFD. These are comparison data, not breaker ratings. Check [startup characteristics](https://www.meanwell.com/newsInfo.aspx?c=5&i=765) against the selected trip curves. For US branch protection specify [UL 489 branch breakers rather than UL 1077 supplementary devices alone](https://code-authorities.ul.com/wp-content/uploads/2014/04/ul_OvercurrentProtectionSupplementary.pdf). Check available fault current and cabinet short-circuit rating. The combined load may require a different supply architecture.

## Distribution blocks to allow for

All counts are individual conductor landings. The 00 position is the incoming feed on each rail. Output positions start at 01. The last two columns include the feed. HOLD and optional loads occupy positions. A paired output needs two terminals. The terminal numbers below are project labels pending actual parts.

| Block | Quantity | Incoming | Allocated outgoing | Outgoing capacity | Total terminals | Free terminals |
| --- | ---: | --- | --- | --- | ---: | ---: |
| [XAC](legend.md#xac) filtered 120 VAC | 1 set | L + N | 4 L, 4 N | 5 L, 5 N | 12 | 2 |
| [XPE](legend.md#xpe) protective earth | 1 | PE | 7 | 9 | 10 | 2 |
| [X5](legend.md#x5) logic accessories | 1 | +5 V and 0L | 4 positive, 5 return | 6 pairs | 14 | 3 |
| [X24A](legend.md#x24a) limits and homes | 1 | +24 V and 0F | 8 positive, 4 return | 10 pairs | 22 | 8 |
| [X24B](legend.md#x24b) buttons and status | 1 | +24 V and 0F | 7 positive, 4 return | 10 pairs | 22 | 9 |
| [XDRV](legend.md#xdrv) drive power | 1 | V+ and V− assumed | 3 positive, 3 return | 4 pairs | 10 | 2 |
| **Total** | **6 sets** | **11** | **53** | **79** | **90** | **26** |

Use covered power distribution hardware suitable for each circuit and its fault rating. Count usable outgoing clamps after the feeder. A product described as “10 out” may mean ten screws or ten pairs. The illustrated PCB distribution style is a low-voltage preference only. No approval is implied for mains, protective earth or drive power. Separate protection devices, shields, switches and component terminals are outside these bus counts.

## Why these feeds

- **XAC** reserves 01 for PS1, 02 for PS2, 03 for PS3, 04 for the spindle VFD and 05 spare. Separate L and N blocks with six positions each. QF1–4 mark branch protection review points. Confirm selection, disconnect and filter placement with the inlet assembly and VFD instructions. Both manual pump supplies are outside this count. No additional outlet or PC branch assumed.
- **XPE** allocates the incoming bond, filter, cabinet, door, backplate, PS3 frame ground, VFD and machine frame. PE9 is a separate motor cable review path, not another XPE position. Confirm the drive manufacturer's grounding scheme. Keep neutral and PE distinct.
- **PS1** gives the 7I95T a dedicated feed and return so accessory current does not share its outgoing wires. The other pair feeds X5. Position 01 serves the SPINX1A, 02–04 serve the three wheels, R05 serves the spindle enable return. P05 and both 06 terminals are free. The 7I73 power option over C1 is on hold and does not consume another PS1 pair.
- **PS2** has one pair per field block. The table includes reserved terminals. X24A proposes I01, I03 and I05 with C01, C03 and C05. Leave P01, P03, P05, P07, P08 and R04 open. X24B reserves P01 for absent I08 and P06 for unresolved I16. C09 serves I09 only. Keep C13 and both probes outside these assignments pending interface selection. The button LEDs are also on hold. The two blocks share one output voltage and one current budget. No inter-block feeder jumpers are required.
- **PS3** has one proposed feed to XDRV with individual XYZ branches and one spare pair. Reserve TB2.2 and TB2.4 unused. Confirm one terminal pair and feed can carry the simultaneous design current. Revisit the topology if they cannot. Keep drive power separate from PS2 even if both prove to be 24 V.

## Pin references and release limits

The [Mean Well HDR-60 terminal drawing, page 4](https://www.meanwell.com/Upload/PDF/HDR-60/HDR-60-SPEC.PDF#page=4) assigns 1 and 2 to negative, 3 and 4 to positive, 5 to L and 6 to N. Pairs 3/1 and 4/2 are an allocation choice. They share a single regulated output. The [HDR-30 drawing](https://www.meanwell.com/Upload/PDF/HDR-30/HDR-30-SPEC.PDF#page=4) has a single output pair and different numbering. If retained, replace the proposed two-feed arrangement with a reviewed distribution stage. The [NDR-480 reference drawing](https://www.meanwell.com/Upload/PDF/NDR-480/NDR-480-SPEC.PDF#page=4) includes FG on TB1.1 in addition to N and L. It is only a footprint for the unconfirmed PS3.

**The VFD is the main open question.** The photographed input appears to read 100–110 V, 20 A. The proposed 120 V supply exceeds the visible upper marking. A separate 120 V circuit would still require verification of voltage compatibility. The spindle output rating cannot establish input demand. Check the supply circuit, filter and protection against combined nameplate input currents, simultaneous starting demand, conductor ratings and available fault current. Neither a 15 A nor a 20 A feeder is assumed adequate. Have the mains design reviewed by a qualified electrical professional. See [equipment ratings and terminal requirements](https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.303).

Each planned PSU terminal accepts one conductor in this schedule. Check the actual devices, bus ratings, branch protection and return domains before replacing project labels with manufacturer markings.
