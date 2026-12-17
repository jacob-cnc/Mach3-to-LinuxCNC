# XYZ scale feedback · MVP design review

[Sheet E04B, page 16](schematics/qet/3040-Review-K.pdf#page=16) · [Wiring legend](schematics/legend.md) · [HAL](../../config/review/xyz-scales.hal.in) · [INI fields](../../config/review/xyz-scales.ini.in)

Jacob has two scales and ordered a third. Plan one nominal 5 µm readhead per axis. Only the purchased listing shows 400 mm. Compare usable strokes with the [minimum spans including homing](axis-review.md#minimum-scale-span-including-homing) and allow for end clearance. The image for TOAUTO B08Y17JX41 shows DE9 1 = +5 V, 2 = 0 V, 3 = A, 4 = B, 5–9 blank. Check each existing unit separately. Connector views can be mirrored. Use molded numbers and verify the mating harness with power isolated.

## F09 scale fit before wiring

Copy [scale-fit.csv](scale-fit.csv) privately. This check reads the proposed inch INI and needs no connected controller, motor settings or host timing run. From main, substitute the actual GUI checkout and worksheet paths.

~~~text
python -B tools/scale_fit.py GUI_ROOT/config/live/industry-mill-live.ini PRIVATE/scale-fit.csv
~~~

A blank sheet reports the required coordinate range for each axis and leaves three holds. Enter a unique physical tag per scale, even for identical models. Use decimal millimetres for all four measurement columns.

- Record low and high usable readhead endpoints expressed in machine coordinates for the proposed mounting. Preserve negative coordinates. A catalogue length alone cannot place the endpoints.
- Enter separate positive allowances at the low and high ends. Support both with the evidence ID for the mounting survey, uncertainty and travel beyond the nominal latch or limits. Leave unresolved values blank.
- Compare the low margin (required low minus usable low minus low allowance) and high margin (usable high minus required high minus high allowance). A surplus at one end cannot offset a shortfall at the other.

The report includes the INI digest. Exit 1 signals review holds, including zero remaining margin. Exit 2 indicates invalid input. Exit 0 covers the supplied geometry only. Physical clearance, stopping behavior, electrical compatibility and scale calibration remain separate checks.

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

### Reading axis travel in Diagnostics

[GUI review 125](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/080f7e7d7d60bccc3f016ae1f871265e9e68760a) adds these LIVE HAL table rows. Substitute y or z for the x prefix. Display values remain in inches.

| Row | Source | Interpretation |
| --- | --- | --- |
| x-pos-cmd | joint.0.motor-pos-cmd | Requested motor position |
| x-pos-fb | Encoder 00 position | Scaled table feedback, dependent on the configured sign and scale |
| x-pulse-estimate | Stepgen 00 position feedback | Estimated travel from generated pulses, independent of actual table motion |

Compare each row's change between the same two settled observations. Different starting origins can make absolute pulse and scale positions disagree. A dash is unavailable. Missing feedback never falls back to a pulse estimate. GUI polls cannot resolve servo timing. Retain raw counts and independent travel measurements for F09.

### Merge with the candidate LIVE profile

The [integrated review patch](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/509a5a15328eb06b4ed1759c681098d9b095256a) already performs the merge on 04201b9. Do not load a second copy. Its placeholder driver name deliberately blocks startup. Existing pulse and following-error examples are unapproved.

1. Keep the review templates out of startup. Replace duplicate motion nets in the draft only. Preserve the SIM loopback as a separate profile. Merge component loads once and confirm the [HAL substitutions](https://linuxcnc.org/docs/stable/html/man/man1/halcmd.1.html) against the installed profile. Merge each INI key into its existing section.
2. Schedule HostMot2 read before motion, evaluate the parent fault logic before the permit gates, then PID before HostMot2 write. The template intentionally has **no writer** for xyz-feedback-permit. Its default false blocks all three PID and stepgen enables. The parent must also inhibit motion and coordinate physical drive enables, faults, Z retention and independent stop circuitry. A software gate alone cannot secure a vertical axis.
3. Require a reviewed, latched fault path for board loss, invalid feedback, implausible travel and following error. A disconnected A/B pair can look stationary. A gate based only on board connectivity is insufficient. A fault must inhibit all axes, prevent automatic catch-up or restart and require deliberate recovery with position re-established. No automatic fallback to step estimates.
4. Supply measured step timing and signed STEP_SCALE independently of ENCODER_SCALE. Derive pulse scale from motor steps, microstepping, drive ratio and lead. Keep the machine in inches through display changes. If 5 µm is one decoded count, expect 200 counts/mm or **5,080 counts/in**. If it is a full A/B cycle, quadrature decoding could give 20,320 counts/in. Resolve with signed raw count change over independent measured travel before entering a value. Never multiply by four solely because the sensor has A and B.
5. Confirm [HostMot2](https://linuxcnc.org/docs/stable/html/man/man9/hostmot2.9.html) pin availability and [PID](https://linuxcnc.org/docs/stable/html/man/man9/pid.9.html) limits. Bound velocity output and stepgen acceleration to the axis envelope. Keep gain, feed-forward, deadband, error clamp and joint following-error limits per axis. PID maxerror limits the calculation and does not trip a fault. Leave software backlash compensation off during initial assessment. Lost motion between motor and table can cause hunting on reversal.

## Feedback discrepancy monitor · offline prototype

[millguard.comp](../../config/review/millguard.comp) and its [optional HAL fragment](../../config/review/millguard.hal.in) are separate from startup. The fragment is intended for review against proposal 53. It supplies the missing permit writer only in a separate simulated trial. Its qualification input defaults false. No live qualification source or limits are assigned.

On qualification all amplifier requests must be off. On each subsequent enable edge, the monitor captures the pulse estimate and scale reading together. Until the first disabled sample inclusive it compares their signed travel from that pair of origins. A discrepancy outside the axis bound clears the common permit and retains the first fault until component reload. The signed residual is available per axis. Qualification loss after arming also latches. Restoring a signal or toggling enable cannot clear the fault.

| Reason | Meaning |
| --- | --- |
| 1 | External qualification lost after arming |
| 2 | Nonpositive, nonfinite or changed travel bound |
| 3 | Invalid position sample |
| 4 | Pulse travel and scale travel diverged |
| 5 | Amplifier request already active on initial qualification |

Channel 0 indicates a global fault. Channels 1, 2 and 3 identify X, Y and Z respectively. Retain the first report before teardown. A reload loses the latch and requires external requalification and position recovery. Do not use reload as automatic recovery.

The proposed TRAVEL_DISCREPANCY field is in machine inches. It requires a measured allowance for compliance, lash, timing, quantization and lead error within the acceptable fault travel. A frozen scale at rest, common-mode error, movement while disabled or a fault smaller than this allowance can escape detection. This monitor cannot establish board health, validate position on its own, or replace following-error protection and independent safety controls.

The [C fixture](../../tools/millguard_fixture.c) exercised the function body with substitute pin storage on Windows. Seven cases passed covering loss of qualification, zero bound, NaN, frozen feedback, active startup, reversed feedback and a changed bound. To repeat offline from the repository root with a C compiler, use a scratch directory.

~~~sh
tmp=$(mktemp -d)
{ cat tools/millguard_fixture.c; sed '1,/^;;/d' config/review/millguard.comp; } > "$tmp/check.c"
cc -Wall -Werror "$tmp/check.c" -o "$tmp/check" || exit 1
for n in 1 2 3 4 5 6 7; do "$tmp/check" "$n" || exit 1; done
~~~

The [LinuxCNC 2.9.6 translator source](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/utils/halcompile.g) generated the C wrapper on Windows using Yapps2 2.2.0. Zig 0.13 cc compiled it to an x86-64 Linux object against the matching RTAPI and HAL headers with `-target x86_64-linux-gnu -DRTAPI -DUSPACE -Wall -Werror -c`. All 19 pin names referenced in the fragment matched the generated exports. The only unreferenced pin was `millguard.qualified`. The exported singleton function is `millguard`.

### Isolated HAL trial

The object was neither installed nor loaded. For new qualification use a disposable Debian 13 / LinuxCNC 2.9.10 / Python 3.13 simulation environment with no hardware access, running controller or shared HAL session. Build the reviewed component in scratch space using [halcompile](https://linuxcnc.org/docs/stable/html/hal/comp.html). The SIM image must have that revision of millguard installed in its module path. Compilation alone does not install it. Never install this fixture on the machine host.

From config/review in that image run `halrun guard-sim.hal` with [halrun](https://linuxcnc.org/docs/2.9/html/man/man1/halrun.1.html). The [standalone trial](../../config/review/guard-sim.hal) uses threads, millguard, logic and the [2.9.6 estop_latch](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.6/src/hal/components/estop_latch.comp). Its [observer](../../config/review/observe_guard.py) reads settled pin values with halcmd. Save stdout, stderr, module revision and exit status. Require exit zero and 17 matching lines in order.

| Checkpoint | Expected result |
| --- | --- |
| default | All permits false |
| stopped | Qualification alone cannot release the latch |
| ready | Fresh reset with no axis requests |
| enabled | All three gates true |
| stopped (five consecutive observations) | Stop asserted, stop released, reset attempted with requests held, requests removed with reset held, reset returned low. Gates remain false throughout |
| ready | New reset edge with requests clear, gates still false |
| enabled | New requests allow all three gates |
| stopped twice | Simulated spindle command validity drops with axes requested. Restoring validity and clearing requests leaves the latch stopped |
| ready | New reset edge permits requests |
| running | XYZ and the synthetic spindle run gate are true |
| trip | Y pulse estimate diverges from frozen measurement. Reason 4, channel 2, all four gates false |
| latched | Restoring the estimate leaves the fault and inhibit in place |

Proposal 61 uses the previous latch fault output to block reset with any outstanding amplifier request. This lets normal requests pass after reset. At GUI commit 6cf42d6 the fixture mirrors the five-input chain and final spindle run gate. It injects validity and readiness directly and keeps the synthetic spindle request high through the Y fault. Only the running checkpoint expects spindle-run.and true. The fixture omits upstream spindle qualification, iocontrol, physical stop circuitry, PID, stepgens and the board. A Windows C replay with substitute pin storage and the 2.9.6 logic, estop_latch and millguard function bodies matched all 17 checkpoints with nine values each. Actual reset pulse timing, independent Machine On and physical stop performance remain unverified.

### LinuxCNC 2.9.4 isolated results

[Guest transcripts](guard-sim-121.txt) record three separate disposable QEMU boots on Debian 13, POSIX non-realtime, with no network, persistent disk or hardware passthrough. This is separate from the 2.9.6 compile check. The module used Debian linuxcnc-uspace-dev 2.9.4-2+deb13u1 halcompile and headers, Yapps2 2.2.0 and Zig 0.13. The C wrapper was compiled with cc -target x86_64-linux-gnu -DRTAPI -DUSPACE -Wall -Werror -fPIC -c and linked with ld.lld -shared. Only the temporary guest image contained the installed module.

The unchanged HAL fixture passed all 17 checkpoints. A second boot using the [reversed Y variant](reverse-y.patch) passed 18. To reproduce the variant apply the patch with git apply in a scratch copy containing guard-sim.hal and observe_guard.py. The extra running checkpoint checks that a synthetic pulse change of +0.1875 alone stays within 0.25. A measured change of -0.1875 then gives a discrepancy of 0.375. Both frozen and reversed cases reported reason 4 on channel 2 and held all three axis gates and spindle run false after the inputs returned to zero. These dimensionless test values are unsuitable for machine tuning.

### Closed-loop model in LinuxCNC 2.9.4

The [standalone model](../../config/review/loop-sim.hal) passed [seven checkpoints](loop-sim-122.txt) in a fresh isolated Debian guest with the same millguard build. It uses the LinuxCNC [integrator](https://linuxcnc.org/docs/stable/html/man/man9/integ.9.html) to model pulse position from velocity. Each synthetic scale adds an independent displacement to that estimate. Only the scale returns to PID feedback. No motion controller, Mesa driver, spindle or physical output is loaded.

| Phase | X | Y | Z |
| --- | ---: | ---: | ---: |
| Initial target and measured position | 0.5 | -0.25 | 0.125 |
| Synthetic scale displacement | 0.125 | -0.0625 | 0.03125 |
| Pulse estimate after correction | 0.375 | -0.1875 | 0.09375 |
| Measured position after command reversal | -0.5 | 0.25 | -0.125 |

All values are in arbitrary model units. If PID followed the pulse estimate alone, the measured position would stay displaced. Instead each measured position returned to target. Raising the Z displacement to 0.5 exceeded the 0.25 model bound. All PID outputs went to zero and channel 3 reason 4 stayed latched when displacement was removed.

To reproduce in a fresh disposable non-root guest with only the simulation module installed, run `halrun -f loop-sim.hal` from config/review. Never source this standalone fixture into another HAL session. The [observer](../../config/review/observe_loop.py) requires three settled samples at each checkpoint. Each row records permit, fault, reason and channel followed by pulse estimate, measured position, velocity and enable for X, Y and Z. The ideal model omits pulse quantization, 5 µm count resolution, latency, acceleration limits, gravity and backlash. Its gains and tolerances have no machine qualification.

### Discrete 5 µm scale model

[LinuxCNC 2.9.4 guest results](count-sim-123.txt) assume 5 µm per decoded count, or 5,080 counts/inch. Verify that assumption on each physical scale. The [quantizer](../../config/review/simcount.comp) rounds the synthetic table position to the nearest signed count before both PID and millguard read it. This model keeps the pulse estimate continuous.

| Steady command in counts | X | Y | Z |
| --- | ---: | ---: | ---: |
| Target | 101.25 | −85.5 | 62.75 |
| Count transitions during one zero-deadband observation | 126 | 252 | 126 |
| Reported counts with 0.51 count model deadband | 101 | −86 | 63 |
| Reported after simulated displacement of +8, −6, +4 counts | 101 | −86 | 63 |
| Reported after command reversal | −101 | 85 | −63 |

The last three observations each had zero count transitions over the sampled interval and zero final PID velocity. The observer waits 0.25 guest seconds between samples. Transition totals depend on scheduling. A stable reading does not establish sub-count accuracy. After reversal, Y read 85 counts for a target of 85.5 while model position was 90.5102 − 6 = 84.5102 counts, approximately 4.95 µm short. Compare independent measurements from both approach directions during qualification. Leave physical deadband and gains unset.

To reproduce use the same isolated guest procedure as the ideal model. Build simcount.comp with the matching guest headers and translator as for millguard. Include both modules only in the disposable image. From a scratch copy of config/review generate the trial with `python3 -B count_model.py > count.hal` and run `halrun -f count.hal` there. The [generator](../../config/review/count_model.py) reuses the ideal model startup. The [observer](../../config/review/observe_counts.py) records count, cumulative transitions, feedback in counts, velocity in inches per second, pulse estimate in counts and enable for each axis. No live profile changes.

### Driver-free integration trial

After the standalone trial has exited, use the same disposable, non-root LinuxCNC 2.9.10 SIM image with the reviewed millguard module installed. No hardware access, other controller or shared HAL session. From main set GUI to the absolute path of the trusted 6881a1f GUI export. The [stager](../../tools/stage_guard_trial.py) checks the seven input file digests before creating a new folder. It substitutes the GUI branch fake Mesa component, inserts the monitor before the restart logic, and supplies synthetic scale bounds with zero gains. Qualification remains disconnected. No changes to either source profile.

~~~sh
set -eu
trial=$(mktemp -d)/guard
python3 -B tools/stage_guard_trial.py "$GUI" "$trial"
(
  export HOME="$trial/home" MILL_HEADLESS=1 MILL_HEADLESS_STOP="$trial/stop"
  cd "$trial/config/trial"
  exec linuxcnc "$trial/config/trial/trial.ini"
) >"$trial/controller.log" 2>&1 &
pid=$!
trap 'touch "$trial/stop"' EXIT
printf 'Trial directory %s\n' "$trial"
for i in $(seq 1 40); do
  kill -0 "$pid"
  if halcmd getp millguard.permit >/dev/null 2>&1; then break; fi
  sleep 1
done
sleep 3
kill -0 "$pid"
HOME="$trial/home" python3 -B tools/observe_guard_trial.py "$trial"
touch "$trial/stop"
wait "$pid"
trap - EXIT
~~~

The [observer](../../tools/observe_guard_trial.py) requires the staged INI path and E-stop state before and after 22 settled reads. Expect three synthetic bounds and 19 false bits, including both axis and spindle gates and the corresponding fake output pins. Preserve the log and exit status. These observations cannot establish field polarity, fault reaction time or actual output state. Do not reset or enable this trial.

Windows staging matched all nine monitor input routes and the function order. Synthetic readings exercised the expected state and rejection of unexpected qualification, spindle output, Y PID enable, Z bound and controller state. Changed INI bytes were rejected before staging. The third guest boot used the staged 77097a0 export. All seven pinned inputs matched 6881a1f. The controller stayed in E-stop at both checks, all 19 observed bits were false, and all three synthetic bounds matched. The observer and controller exited successfully. The captured controller log tail was empty. No reset, motion, tuning or physical qualification was attempted. The 2.9.6 runtime remains untested.

## P8.I2 feedback viewer 167

Run `python -B tools/build_loop_view.py Mill-Scale-167.html` from the repository root with a new output name. Open the resulting file locally. Select an axis, choose Disturbance in the Window list and use the slider to inspect the correction. Export writes the full selected axis in the displayed units.

[Recorded CSV](loop-167.csv) contains 1,200 consecutive samples from the isolated synthetic LinuxCNC HAL model. [Model generator](../../config/review/wave_model.py) uses the existing quantized loop. [Stream fixture](../../config/review/wave_stream.py) supplies command steps at tick 50, a displacement at 450 and reversal at 800. No sampler overruns were reported. The period is nominally 1 ms in a non-realtime guest. The timestamps are model ticks, with no wall-time or latency claim. Positions are rounded to six decimal inches in the source. At tick 450 the XYZ command-minus-feedback errors are approximately −40, +30 and −20 micrometres. At tick 799 all three displayed errors round to zero while pulse estimates differ from the commands. This is synthetic behavior only.

For Claude's proposed Diagnostics integration, the [draft HAL](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/94c47bd/config/live/hm2-7i95t.hal) has axis-prefixed pos-cmd, pos-fb, pulse-estimate and pid-out signals. Use motor coordinates for all positions. PID output is velocity. The derived command-minus-feedback difference is separate from PID internal error and the motion controller's following error. Keep raw counts, enable, home and validity alongside any future capture. Mark gaps on link loss, overrun, missing ticks or reference changes. Do not interpolate across gaps. The fixture viewer rejects incomplete sequences. No controller connection, gain changes or GUI integration are included.

## Minimum release evidence

### F09 count worksheet

The [proposed Diagnostics display](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/eb7917dcf4b85e074f55de25d344daddc31528b8) separates raw F09 counts from following error. X, Y and Z correspond to joints 0, 1 and 2. Each pair shows current error and the controller's peak magnitude in machine inches, independent of the display unit toggle. See the [LinuxCNC joint fields](https://linuxcnc.org/docs/2.9/html/config/python-interface.html) `ferror_current` and `ferror_highmark`.

Missing or invalid values show `--`. Stale data or a live Mesa trip clears the readings. The high mark comes from the controller and may predate the current capture. These readings cannot establish which sensor supplies position feedback, and a simulated reading provides no physical tracking evidence.

[Proposal 76](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/dd9144047d8797d9c58eca74b04f1fda763a61f5) adds paired endpoint capture to LIVE Diagnostics for a future independently approved survey. Record F09 start and end each consume the next status sample. Complete pairs appear as F09 interval rows in Save log. The feature does not command movement or establish isolation. An interrupted sequence, over 0.5 seconds between samples, machine power on, missing counts, stale data or a Mesa trip discards the interval. Status timing cannot exclude a reset between samples.

[Proposal 87](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/1b9c2f3d1d85ea6c54d07236d70697f0c6afea75) adds an optional F09 label. Select the observed axis and phase before recording the start. The label locks for that interval and clears on completion or discard. The importer copies the label and leaves travel blank. Check labels against independent notes. A mislabeled interval needs a new observation because the reviewer rejects edits to recorded labels. Older unlabeled intervals still work.

For a previously saved private log, run `python -B tools/import_scale_log.py LOG.json NEW.csv`. Each row contains XYZ before and after counts and the log SHA-256 with its one-based row number. Keep the original log. Select the nine reviewed intervals, then fill any missing labels and signed travel from independent notes. Never infer those fields from channel order. Run `python -B tools/scale_review.py NEW.csv --log LOG.json --count-tolerance N` with the original export and the independently chosen uncertainty N. Keep its bytes unchanged. Do not combine readings across restarts.

The review JSON identifies the selected log interval under each phase's evidence_id. With --log, the reviewer also prints every unused interval to standard error with its one-based JSON log row, original label and signed ENC0/1/2 count changes. Retain these notes alongside the report. Investigate excluded observations such as rest drift separately. The pitch calculation and exit status cover only the selected nine intervals.

The importer reports coverage of the nine axis and phase labels. For example, nine intervals with X rest repeated and one unlabeled row can cover only seven labels. Use the printed CSV line numbers to find repeated or unlabeled observations in the original export worksheet. Line 1 is the header. The evidence ID points to the original JSON log row, which may differ from the CSV line. Even 9/9 establishes label coverage only. The importer preserves every interval and leaves travel blank.


The reviewer checks each imported ID against the export digest and row number, requires six identical integer readings and rejects repeated intervals. A matched log confirms agreement with the supplied file only. It cannot authenticate the sensor, validate handwritten travel or establish that the declared axis moved. For each phase compare active_channels and raw_deltas in ENC0, ENC1, ENC2 order with the physical observation. A swapped channel stays on hold. The tool never remaps wiring. Manual sheets retain log_endpoints_matched false.

Offline reproduction uses `python -B tools/check_scale_capture.py GUI_EXPORT` in the Windows mock environment. Nine synthetic pairs yielded 5080, −5080 and 20320 counts/inch. These are test inputs only.

[Proposed LIVE Diagnostics](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/6440b138dad88568ab0dec277a613c578ea5de2a) shows signed raw counts for X, Y and Z together. These are cumulative counts independent of display units. The worksheet takes differences. A dash indicates a missing reading. A latched Mesa trip suppresses all three. Use stationary endpoints for comparison because GUI polls are asynchronous. For transient analysis keep synchronized HAL traces.

For direct transcription use a private copy of [scale-readings.csv](scale-readings.csv). Record the three signed integers at the start of the interval, then all three at the end. The proposed Diagnostics row displays X, Y, Z in ENC0, ENC1, ENC2 order. These labels reflect the proposed channel assignments. Identify the physically observed axis independently. Discard intervals with unavailable readings, link loss, resets or wrap. Never substitute zero for a missing value. Supply signed independent travel and a trace ID on every row. The same command below accepts this file and calculates the differences automatically.

For existing differences copy [scale-survey.csv](scale-survey.csv) privately. The [lathe mapping incident](https://github.com/jacob-cnc/Industry-CAM-Engine/blob/ff97050/session-notes/2026-05-18-encoder-mapping-discovery.md) is why every observation covers all three channels. Use previously captured, drive-inhibited observations with independent travel measurements. For each axis enter a stationary interval and two opposite signed distances in mm. Enter signed end minus start **raw counts** for ENC0, ENC1 and ENC2 from each same interval. Exclude resets and counter wraps. Preserve the underlying traces and identify them in the evidence column.

Run `python -B tools/scale_review.py PRIVATE/scale-survey.csv --count-tolerance N` with N replaced by a predeclared nonnegative count uncertainty for the travel measurement. This allowance applies only to the moving channel. The report compares both passes with the two candidate pitches and either sign. A negative result means counts decrease for positive travel. Resolve polarity once and review it independently. Never infer drive polarity from the scale sign.

Exit 2 indicates incomplete or malformed data. Exit 1 means hold the set for review. Exit 0 means all three observations fit unique signed candidates. Endpoint differences can hide transient noise or count loss. Inspect the original traces separately. The tool cannot enable motion or validate runtime fault handling.

### Commissioning boundary

Use [F09](survey.md) for identity and travel. First observe with drives inhibited and the machine secured. Establish that each scale changes only its own channel, with correct sign and magnitude over known travel in both directions. Verify no count drift at rest. Keep gravity-loaded Z supported under the approved procedure. Incremental counts do not preserve absolute position after power loss. Verify switch homing and usable travel independently.

Before powered feedback, require a qualified review of the stop chain, travel protection, direction, limits, actuator inhibit and Z protection. Demonstrate loss and reversed-feedback handling in simulation before any live trial. Qualify one axis at a time under an approved restricted-motion procedure before coordinated motion or cutting. Record actual reversal error, settling and following error against agreed limits. No tuning or hardware approval is implied by the drawing.

### XYZ path 168

Run `python tools/build_loop_view.py Mill-Position-168.html` from the repository root and open the result locally. Select Disturbance and compare XY, XZ, YZ and Isometric at tick 450. The small green circle tracks scale feedback and the larger dashed-path marker tracks command. All views fit the selected window at equal horizontal and vertical scale. XY shows both large shifts, XZ and YZ isolate the smaller Z shift against each horizontal axis. Isometric shows all three together but motion along (1,1,1) projects to a point. Prefer the plane views and numeric readouts for diagnosis.

Selecting the tick 449 origin subtracts the same pre-event feedback vector from both paths. The plot recenters automatically. Only the XYZ readout changes with translation. This illustrates offsets without a controller WCS. Waveforms and CSV retain motor coordinates in the selected units. The synthetic trace provides no physical accuracy evidence.
