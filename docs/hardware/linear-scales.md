# XYZ scale feedback · MVP design review

[Sheet E04B, page 16](schematics/qet/3040-Review-H.pdf#page=16) · [Wiring legend](schematics/legend.md) · [HAL](../../config/review/xyz-scales.hal.in) · [INI fields](../../config/review/xyz-scales.ini.in)

Jacob has two scales and ordered a third. Plan one nominal 5 µm readhead per axis. Only the purchased listing shows 400 mm. Match usable strokes to actual travels and allow for end clearance. The image for TOAUTO B08Y17JX41 shows DE9 1 = +5 V, 2 = 0 V, 3 = A, 4 = B, 5–9 blank. Check each existing unit separately. Connector views can be mirrored. Use molded numbers and verify the mating harness with power isolated.

## E04B · proposed TB1 allocation

| Device | Joint / encoder / stepgen | DE9 1 → +5 V | 2 → GND | 3 → QA | 4 → QB | A/B jumper pair | Leave TB1 open |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LSX | X / 0 / 0 | 6 | 3 | 1 | 4 | W21 / W19 | 2, 5, 7, 8 |
| LSY | Y / 1 / 1 | 14 | 11 | 9 | 12 | W11 / W9 | 10, 13, 15, 16 |
| LSZ | Z / 2 / 2 | 22 | 19 | 17 | 20 | W5 / W3 | 18, 21, 23, 24 |

Numbers in the four center columns are **TB1 terminal numbers**. The [7I95T manual](../../reference/mesa/manuals/7i95tman.pdf) covers input selection, TB1 and encoder operation. The drawing assumes single-ended quadrature on the positive inputs. The factory differential setting differs. Verify output type, levels, source or sink requirements and board orientation before selecting single-ended A/B. No index wiring or index homing. Keep unused complementary terminals open. Confirm shielding and cable routing away from drive and VFD conductors. Do not use the connector shell as signal return.

Allow three numbered DE9 mates or breakouts with strain relief, matching actual connector gender. TB1 supplies each head from the A1 branch. Check head current, inrush, cable drop, total protected encoder load, F1 and the PS1 budget. No parallel X5 feed. The [candidate pin file](firmware.md) has six multiplexed channels. Confirm installed firmware, actual HostMot2 name and at least three enabled encoders and three stepgens. Multiplexer pin groups are not channel assignments. Keep TB2 free. The 7I73 handwheels remain jog requests.

## Mill control contract

Reuse the raw-scale path from [Industry CAM ff97050](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050f57cd532e6461fd790b5679ba55b200d2/industry-cam.hal). No lathe channel swap, diameter conversion, vernier estimator, controller address or tuning values. Each mill joint has one position loop.

    motion motor-pos-cmd ──► PID command
    table scale ──► encoder.position ─┬─► PID feedback
                                      └─► motor-pos-fb ──► actual DRO / following error
    PID velocity ──► stepgen ──► existing step/direction drive ──► axis
    stepgen.position-fb ──► pulse estimate for diagnostics only

Use the current actual-position GUI path. Never substitute commanded motion for a missing scale. Monitor encoder raw counts, measured travel, joint following error and pulse estimate separately. Compare changes from a common origin because a step accumulator and an incremental scale may start at different positions.

### Merge with the candidate LIVE profile

The [integrated review patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/509a5a15328eb06b4ed1759c681098d9b095256a) already performs the merge on 04201b9. Do not load a second copy. Its placeholder driver name deliberately blocks startup. Existing pulse and following-error examples are unapproved.

1. Keep the review templates out of startup. Replace duplicate motion nets in the draft only. Preserve the SIM loopback as a separate profile. Merge component loads once and confirm the [HAL substitutions](https://linuxcnc.org/docs/stable/html/man/man1/halcmd.1.html) against the installed profile. Merge each INI key into its existing section.
2. Schedule HostMot2 read before motion, evaluate the parent fault logic before the permit gates, then PID before HostMot2 write. The template intentionally has **no writer** for xyz-feedback-permit. Its default false blocks all three PID and stepgen enables. The parent must also inhibit motion and coordinate physical drive enables, faults, Z retention and independent stop circuitry. A software gate alone cannot secure a vertical axis.
3. Require a reviewed, latched fault path for board loss, invalid feedback, implausible travel and following error. A disconnected A/B pair can look stationary. A gate based only on board connectivity is insufficient. A fault must inhibit all axes, prevent automatic catch-up or restart and require deliberate recovery with position re-established. No automatic fallback to step estimates.
4. Supply measured step timing and signed STEP_SCALE independently of ENCODER_SCALE. Derive pulse scale from motor steps, microstepping, drive ratio and lead. Keep the machine in inches through display changes. If 5 µm is one decoded count, expect 200 counts/mm or **5,080 counts/in**. If it is a full A/B cycle, quadrature decoding could give 20,320 counts/in. Resolve with signed raw count change over independent measured travel before entering a value. Never multiply by four solely because the sensor has A and B.
5. Confirm [HostMot2](https://linuxcnc.org/docs/stable/html/man/man9/hostmot2.9.html) pin availability and [PID](https://linuxcnc.org/docs/stable/html/man/man9/pid.9.html) limits. Bound velocity output and stepgen acceleration to the axis envelope. Keep gain, feed-forward, deadband, error clamp and joint following-error limits per axis. PID maxerror limits the calculation and does not trip a fault. Leave software backlash compensation off during initial assessment. Lost motion between motor and table can cause hunting on reversal.

## Minimum release evidence

### F09 count worksheet

Copy [scale-survey.csv](scale-survey.csv) privately. The [lathe mapping incident](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/session-notes/2026-05-18-encoder-mapping-discovery.md) is why every observation covers all three channels. Use previously captured, drive-inhibited observations with independent travel measurements. For each axis enter a stationary interval and two opposite signed distances in mm. Enter signed end minus start **raw counts** for ENC0, ENC1 and ENC2 from each same interval. Exclude resets and counter wraps. Preserve the underlying traces and identify them in the evidence column.

Run `python -B tools/scale_review.py PRIVATE/scale-survey.csv --count-tolerance N` with N replaced by a predeclared nonnegative count uncertainty for the travel measurement. This allowance applies only to the moving channel. The report compares both passes with the two candidate pitches and either sign. A negative result means counts decrease for positive travel. Resolve polarity once and review it independently. Never infer drive polarity from the scale sign.

Exit 2 indicates incomplete or malformed data. Exit 1 means hold the set for review. Exit 0 means all three observations fit unique signed candidates. Endpoint differences can hide transient noise or count loss. Inspect the original traces separately. The tool cannot enable motion or validate runtime fault handling.

### Commissioning boundary

Use [F09](survey.md) for identity and travel. First observe with drives inhibited and the machine secured. Establish that each scale changes only its own channel, with correct sign and magnitude over known travel in both directions. Verify no count drift at rest. Keep gravity-loaded Z supported under the approved procedure. Incremental counts do not preserve absolute position after power loss. Verify switch homing and usable travel independently.

Before powered feedback, require a qualified review of the stop chain, travel protection, direction, limits, actuator inhibit and Z protection. Demonstrate loss and reversed-feedback handling in simulation before any live trial. Qualify one axis at a time under an approved restricted-motion procedure before coordinated motion or cutting. Record actual reversal error, settling and following error against agreed limits. No tuning or hardware approval is implied by the drawing.
