# E06 · Fixed operator panel BOM and connection schedule

**Revision A · proposed electrical assignments.** The owner builds the enclosure and panel. This schedule defines electrical interfaces only. Device tags map to the [master register](io-register.md). Numbers following P1 or P2 are 7I73 header contacts. TB numbers belong to the 7I95T. Do not confuse header numbering with logical panel IDs P00–P06.

Review G uses the [owner candidates](panel-selections.md) first. Schneider and Grayhill parts below are alternatives only.

## Parts to evaluate

| Tag | Qty | Candidate or electrical specification | Ordering check |
| --- | ---: | --- | --- |
| SB1 | 1 | [Schneider Harmony XB5AA31](https://www.se.com/us/en/product/XB5AA31/) green momentary 1NO, Cycle Start | Verify contact markings and minimum switching load |
| SB2 | 1 | [Schneider Harmony XB5AA41](https://www.se.com/uk/en/product/XB5AA41/) red momentary 1NO, Cycle Pause | Verify actuator profile and label PAUSE. Distinct from emergency stop |
| HW1–3 | 3 | Wired 5 V incremental MPG, 100 tactile detents/rev, single-ended quadrature A/B, one decoded count per detent | Obtain exact datasheet, current and connector drawing. Reject 12/24 V signals and unreviewed differential outputs |
| RV1–2 | 2 | 10 kΩ linear panel potentiometer with mechanical center detent, matching pointer knobs | Verify actual center resistance, bushing, shaft and reference loading. Use an explicit 100% midpoint calibration |
| SW1–2 | 2 | Maintained single-pole six-throw rotary, non-shorting, six positive stops, low-level contacts, pointer knobs | Verify common and throw order by continuity. Do not substitute binary-coded switches without revising decode |
| XT1 / XT2 | 1 each | Keyed 40-way and 34-way IDC breakouts with numbered terminals and matched ribbons | Confirm pitch, pin 1 and orientation against the actual board and breakout |
| J1 link | 1 | Labeled powered Smart Serial harness, twisted pairs and strain relief | Verify pin mapping end to end. Keep separate from Ethernet |
| Identification | 1 set | X/Y/Z, START, PAUSE, FEED, SPINDLE, RAPID and JOG labels | Use position numbers on jog selector until scales are qualified |

### Component shortlist

| Tags | Candidate | Fit and unresolved checks |
| --- | --- | --- |
| RV1, RV2 | [Alps Alpine RK09L1120036](https://tech.alpsalpine.com/e/products/detail/RK09L1120036/) | 10 kΩ, 1B taper, center detent, screw bushing, 15 mm flat shaft. Horizontal PCB terminals require lead support or a carrier. Confirm pointer knob fit, panel thickness and contamination protection. |
| SW1, SW2 | [Grayhill 71BDF30-01-1-AJN](https://grayhill.com/products/rotational-controls/rotary-switches/multi-deck-rotary-switch/71/71bdf30-01-1-ajn/) | Adjustable non-shorting selector candidate. For the fallback only, require exactly four accessible positions, one pole and reliable switching at the 7I73 pull-up current. Verify the order drawing because the product page also shows alternate ordering codes. No panel seal assumed. |

At the 7I73's 10 kΩ pull-up, selector contact current is only about 0.33 mA for a 3.3 V pull-up. Confirm the actual pull-up voltage and low-level contact suitability. A high maximum contact rating alone is insufficient.

These are evaluation parts. Handwheel selection still needs a model-specific drawing and current rating. No color-based wire assumptions. Confirm each manufacturer's terminal drawing before purchase. Preserve the existing hardware stop pending E03 review. See [E06 panel circuits](schematics/README.md).

## Device-to-controller schedule

| Tag / ID | Device endpoint | Controller endpoint | Interpretation |
| --- | --- | --- | --- |
| SB1 / I10 | C and NO, verify actual marking | 7I95T TB6.16 IN10, shared COM TB6.18 | Field supply and common polarity pending F02/F06. Fresh press only |
| SB2 / I11 | C and NO, verify actual marking | 7I95T TB6.17 IN11, shared COM TB6.18 | Same field domain as SB1. HAL hold, never a toggle |
| HW1 / P00 | X A / B | P2.14 / 15, ENC0 | Positive count verified against intended X direction |
| HW2 / P01 | Y A / B | P2.16 / 17, ENC1 | Verify independently |
| HW3 / P02 | Z A / B | P2.18 / 19, ENC2 | Verify independently |
| HW1–3 power | V+ and 0 V per wheel | Proposed fused 5 V distribution and logic return, reference P2.22 GND | Size separately after MPG current review. Do not assume P2.32/34 can source all three |
| RV1 / P03 | CCW end / wiper / CW end | P2.1 GND / P2.3 IN0 / P2.11 AVDD | Feed override |
| RV2 / P04 | CCW end / wiper / CW end | P2.2 GND / P2.4 IN1 / P2.12 AVDD | Spindle override |
| SW1 / P05 | Common / throws 1, 2, 3, 4 | P1.1 GND / P1.11, 12, 13, 14 | IN16–19, active low. Mock rapid 5 / 25 / 50 / 100% |
| SW2 / P06 | Common / throws 1, 2, 3, 4 | P1.2 GND / P1.15, 16, 17, 18 | IN20–23, active low. Same physical detent in both jog modes |

The [7I73 manual](https://www.mesanet.com/pdf/parallel/7i73man.pdf) identifies the analog header as P2 in the connector table and J2 in the reference-voltage prose. Verify AVDD on the actual board before connecting pots. Use only the analog reference for the pot high ends. IN0–3 analog range is 0–3.3 V. Never apply 5 V to these analog inputs. Two 10 kΩ pots draw about 0.66 mA together at 3.3 V.

## Decode contract

Select no keypad and no LCD, with software mode 1 as the candidate. This frees P1 KEY8–KEY15 as inputs with pull-ups. Both selectors consume all eight. A keypad would conflict. Keep P2.20/21 free for a potential fourth counter. Inspect emitted HAL pin names before binding.

- For each selector accept exactly one stable low contact. Map throws 1–4 to codes 1–4. Treat throws 5 and 6 as reserved, pending external pull-ups on P2.7–10. Suppress transitions and flag persistent open or multiple contacts. No invalid code may select maximum rapid or cause a jump. Inhibit wheel commands and rebase on an invalid jog state.
- Map each pot through measured low, center and high points. A straight 0–150% feed mapping gives 75% at center, and 50–120% spindle gives 85%. Use two linear segments with 100% at center. Validate noise, deadband, loss of reference and broken wiper behavior. A floating input is not a reliable fault detector.
- Mock branch b077fa6 uses 0.100 in/count at jog setting 4. At 100 counts/rev that requests 10 inches per turn. Keep this simulation-only pending review. Verify count decoding, 8-bit counter rollover in analog mode and no replay after link recovery.
- Verify emergency-stop independence, held Start, Pause during GUI loss, disconnection, reconnect and both unit modes with motion inhibited before supervised motion tests.

## Initial profile and panel transition

The [initial draft](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/59b1b754d745bed634f2c4124677795cd7a08668) pairs PANEL = absent with no-panel.hal and sserial_port_0=xxxxxxxx. In the [2.9.6 parser](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/hostmot2.c#L478-L506), digits select modes while x skips channels. The earlier string of zeros selected mode 0. Preserve the startup inhibit. Verify actual pin ownership separately.

| Function | Initial request or display | Later E06D-F source |
| --- | --- | --- |
| P00-P02 | No wheel readings | P2.14-19, ENC0-2 on A3, independent of A1 linear scales |
| P03 and P04 | Fixed 100% each | P2.3 and P2.4, calibrated analog wipers |
| P05 | Fixed code 2, 25% rapid | P1.11-14, IN16-19 |
| P06 | Code 0, wheels inhibited | P1.15-18, IN20-23 |
| I10 and I11 | Cabinet contacts remain available | Stay on A1, independent of panel presence |

For later review use channel zero mode 1 (1xxxxxxx) for the analog inputs and wheel counters. Verify the emitted signals and no-keypad configuration first. Keep throws 5 and 6 open pending bias approval. While open, either blank position is indistinguishable from a broken common. Treat both as invalid. Replace fixed writers and the absent flag together only after selector decoding, pot calibration, counter rollover and link-loss inhibition are demonstrated. A fitted panel losing communication must never fall back to these fixed defaults.

## Smart Serial channel 0 candidate

| 7I95T TB4 | 7I73 J1 contact | Function relative to 7I73 |
| --- | --- | --- |
| 17 / 16 | 1 / 2 | RX− / RX+ |
| 15 / 14 | 3 / 6 | TX− / TX+ |
| 13 | 4 and 5 | Logic return |
| 18 | 7 and 8 | Protected +5 V candidate, conditional on power budget |

Cross-check the [7I95T TB4 table](https://www.mesanet.com/pdf/parallel/7i95tman.pdf) against the 7I73 J1 table, actual cable orientation, voltage drop and jumper options. Choose one approved power path. Do not parallel supplies or attach J1 to a network switch.

[Owner candidates and proposed six-position selectors](panel-selections.md) are included in review G.

## Ribbon breakouts

Use a private copy of the [C2 and C3 continuity worksheet](schematics/ribbons.csv) for each pair of disconnected ribbon and breakout assemblies. The first eight columns come from the legend. The socket column names the intended A3 header position. C1 is a separate powered harness with shared branches and is excluded.

Record every observed screw terminal by its printed ID in `observed_terminals`, for example `XT1.1`. Use `OPEN` for no continuity or list all terminal IDs separated by spaces for multiple paths. Enter a traceable record in `evidence_id`. Leave unobserved cells blank. Include unused contacts. The template contains 22 proposed, four held and 48 unused field assignments. Matching continuity cannot release held circuits or authorize field wiring.

Run `python -B tools/ribbon_review.py --observations PRIVATE_COPY.csv` from the repository root. Exit 1 reports incomplete or mismatched observations. Exit 2 indicates a changed reference or input error. Exit 0 means the reported mappings agree. Review source records separately. Without arguments the script checks only the blank template against the legend. After a design change, generate a new file with `--generate NEW_TEMPLATE.csv` and compare it before replacing the template. Preserve completed records with their original revision.

Review G uses one of each item below. The owner screenshots identify the selected variants. Verify delivered parts against the [Mesa connector tables](https://www.mesanet.com/pdf/parallel/7i73man.pdf). The ribbon and adapter are passive extensions in E06D–F. The drawing labels identify the intermediate screw terminal and cable, not additional electrical nodes in the CAD netlist.

| Tag | Candidate | Route and evidence |
| --- | --- | --- |
| XT1 | [Willwewon IDC40](https://www.amazon.com/dp/B0G2RK5YHD), 2×20 male DIN breakout | P1 via C2. Listing diagram shows 1:1 with separate odd and even rows. Allow 113 × 87 × 53 mm plus cable clearance. |
| C2 | [MTDELE 40-way](https://www.amazon.com/dp/B0DBYZ15PL), 20 cm female to female | One installed, one spare per pictured pack. Confirm socket keying, pitch, full contact population and reach. |
| XT2 | [Jienk IDC34](https://www.amazon.com/dp/B0BML7R8BL), 2×17 male DIN breakout | P2 via C3. Numbered terminals visible. Straight-through routing assumed pending continuity. |
| C3 | [Fielect IDC34](https://www.amazon.com/dp/B0817MJL55), 30 cm | One installed, one spare per pictured pack. Confirm two female sockets and no crossover. |

1. With the ribbon and breakout disconnected from all electronics and field wiring, identify pin 1 on both ends by markings. Check 2.54 mm connector pitch and clearance. Do not rely on wire color.
2. Verify that each numbered socket contact reaches only the same numbered screw terminal. Check all 40 and 34, including the unused positions, for shorts and missing contacts. Record any mismatch before connecting a board.
3. Use [XT1](schematics/legend.md#xt1) and [XT2](schematics/legend.md#xt2) for lookup. No field connections on unused positions. Leave reserved selector throws open pending bias review. Confirm both pin-1 orientations and full seating before energizing.


## P5.4 offline 7I73 count review

The [Mesa 7I73 manual, encoder inputs](https://www.mesanet.com/pdf/parallel/7i73man.pdf) specifies eight-bit counters when analog inputs are enabled. The [synthetic example](panel-synthetic.csv) exercises both rollover directions, lost samples, a reserved selection, recovery and fresh XYZ counts. Run from main with Python 3.11.

~~~text
python -B tools/review_panel_trace.py docs/hardware/panel-synthetic.csv --max-per-tick 4
~~~

Use consecutive tick numbers including invalid samples. Set valid to 1 only for synchronized fresh panel data. A dropped or invalid frame needs an explicit 0 row. Do not treat absence of the optional panel as a link recovery. Selector is the settled logical jog code. Raw columns are unsigned counter bytes, never an assumed conversion of LinuxCNC extended counts. Accepted columns are observed signed count increments admitted to the jog path, before axis scaling, with matching positive direction. Do not substitute position differences. Real capture bindings remain open.

The review expects zero increments while invalid or reserved and a new baseline on the first assigned selection after link recovery. With uninterrupted data, a reserved selection tracks counts without accepting movement. The next assigned tick compares with the immediately preceding sample. The example bound of four counts is synthetic. Independently establish worst-case rate and sample spacing before interpreting real traces. A full wrap between samples can appear as zero. No byte-only test can rule that out.

Exit 0 means the supplied counts match this model, 1 reports holds and 2 reports malformed input. This tool reads a file only. It does not implement a real-time inhibit or establish override recovery.

## P5.4 simulated wheel recovery 161

[Review branch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/a23e470) adds wheel-data-valid separately from the cabinet Start circuit. SIM defaults true. The no-panel live draft sets it false. The shared HAL drops wheel enable on invalid data and delays re-enable by 3 ms at the simulated 1 ms period. Motion observes a new count baseline while disabled. Movement during recovery is intentionally discarded.

In a fresh isolated LinuxCNC SIM guest only, set MILL_SIM_WHEEL_RECOVERY=1 and select test_wheel_recovery_stream alone. The streamer owns the counts and validity until shutdown. At selector 2 in incremental mode the starting XYZ (1, 1, -1) inches were unchanged after two invalid samples and after restoring validity with counts (-100, 200, -300). A further (+1, -1, +1) produced (1.001, 0.999, -0.999). This checks settled positions and enable states. It does not measure transient travel or stopping distance.

No physical 7I73 health writer is assigned. Coherent data updates, actual thread order, rollover handling, recovery delay, both physical wheel modes and override behavior remain open. The earlier raw-byte model operates before this additional enable delay.

### R14 transfer timing 179

The [current GUI profile](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/aaa1030/config/live/industry-mill-live.ini) remains PANEL = absent. The no-panel file sets wheel-data-valid false. A fitted 7I73 still needs a verified source. The SIM constant belongs only in SIM.

LinuxCNC v2.9.6 [exports port_state and fault-count](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/sserial.c#L855-L907). The [read phase](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/sserial.c#L2076-L2087) updates remote pins when state is 3. The [write state machine](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/sserial.c#L1846-L1886) enters 3 from startup without processing a normal exchange on that transition. The [fault accumulator](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/drivers/mesa-hostmot2/sserial.c#L1739-L1764) updates in the write path and decays. A direct running-state AND zero-fault test before write can expose a failed sample. A delay on enable alone does not correct the ordering while already enabled.

[Offline candidate](../../tools/panel_buffer.py) delays XYZ together by one period. At the consumer instant on tick N, discard pending data if board freshness or running state is lost. Otherwise publish only the qualified N-1 tuple. After write N, retain the new tuple only if the port ran at both phases, board data was fresh and the post-write counter is zero. Invalid output means drop wheel-data-valid, hold counts and let the existing recovery gate establish a baseline. A fault detected at write N may still permit the previously qualified N-1 sample that tick. Never combine delayed validity with undelayed counts.

Before considering this candidate for a fitted profile, establish the actual channel, firmware, pin names, thread ordering, independent board freshness and whether each failed or repeated remote exchange is observable. Check that fault increment exceeds decrement, startup, retained frames, remote errors, reconnect and the rolling count width. Capture both read and post-write status alongside raw and published counts. If a stale frame can look healthy, require a transfer-specific validity source. A zero accumulator alone cannot prove freshness. No live HAL binding or motion approval follows from the model.

Run `python -B -m unittest discover -s tools -p "test_panel*.py"` from main. Synthetic failures include a three-axis jump with an error reported at write, restart transitions, board loss and repeated ticks. The separate raw-byte tests cover wrap and recovery.

### R14 synchronized transfer review 199

Run the [combined synthetic capture](panel-buffer-synthetic.csv) from main. The original nine-column format still checks consumer deltas only.

~~~text
python -B tools/review_panel_trace.py docs/hardware/panel-buffer-synthetic.csv --max-per-tick 4
~~~

Use one row per consecutive servo tick starting with an empty buffer. In the extended format, read_x/y/z are the new unsigned counter bytes. Record board freshness and port running state at read, then running state and fault accumulator after write. The original raw_x/y/z columns are the bytes presented to the consumer before that write. Include held values even on invalid ticks. The selector and accepted deltas belong to the consumer tick. Preserve the original capture separately.

The checker replays the candidate buffer and compares the observed validity and XYZ tuple before checking accepted motion. Tick 2 publishes the preceding good transfer while its own failed tuple is discarded. Tick 3 holds the previous bytes with validity low. Tick 4 has a reserved selector. Tick 5 establishes the new baseline. The two reported recoveries include initial startup. The final read must qualify and the capture must include a fault after a running read. The example bound is synthetic.

Matching this model cannot prove that the supplied freshness flag detects a repeated frame, or that a fitted driver samples these phases in order. No LIVE writer or panel enable is provided.

### P8.I3 compound handwheel investigation

**Recommendation for the MVP** — keep three independent wheels. Two simultaneous hand turns already allow independent adjustments. They do not guarantee a straight path. A future compound mode would address one distinct need, moving along an angled line from a single wheel. This is a proposed interpretation for owner review. No control, hardware assignment or motion binding has been added.

| Question | Candidate for a separate simulation |
| --- | --- |
| Plane and source | XY only, with Z fixed. Defer XZ and YZ because either would introduce vertical motion. Use the X wheel only after explicit selection at rest. Show the source, direction arrow, angle and distance per count on Manual. Do not repurpose reserved switch positions. |
| Direction | Measure the angle counterclockwise from machine +X toward +Y. Negative counts reverse the same line. Exclude rotated work frames until the operator display identifies the frame unambiguously. |
| Scale | Incremental only. Use the [existing SIM selector](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/aaa1030/config/sim/mill-panel-sim.hal) settings 1 and 2 for initial comparison, 0.0001 and 0.001 inch per decoded count along the line. Exclude coarse, invalid and velocity settings. Confirm counts per detent separately. |
| Travel | Require homing and a reviewed, clear XY segment at fixed Z. Intersect its permitted signed distance with both axis travel envelopes, including stopping allowance. Reject the whole increment outside that interval. Clipping one component would change the heading. |
| Cancellation | On stale or missing data, a counter discontinuity, conflicting wheel activity, mode or selector change, lost reference, fault or loss of permission, cancel the coupled request and discard pending counts. Require observed rest, stable fresh baselines on all wheels and deliberate reselection. Never route an in-progress turn straight back to independent jogging. |

For a paper comparison use signed distance d = counts × scale and component changes (d cos θ, d sin θ, 0). Sum the distance before rounding displayed coordinates. Ten counts at setting 2 along a 3–4–5 direction give (+0.006, +0.008, 0) inches or (+0.1524, +0.2032, 0) mm. Switching display units leaves the distance unchanged. With only 0.007 inch of available +Y travel after allowances, the proposed endpoint fails even when X has room. At 45 degrees both components are about 0.007071 inch for the same 0.010-inch distance. Assigning 0.010 inch to both axes would overshoot the requested distance by about 41%.

A separate simulation would need to establish coordinated interpolation, bounded stopping on interruption and no replay after recovery. Compare axes, diagonals, reversal, either-axis rejection, a stale frame during a turn and conflicting inputs. The [current Manual design](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/aaa1030/gui/manual/manual_tab.py) keeps count processing outside Qt. Preserve that separation. The [R14 transfer issue](#r14-transfer-timing-179) also applies. Owner agreement and separate simulation remain prerequisites for any motion binding.
