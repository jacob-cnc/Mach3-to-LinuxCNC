# R19 review: compound jog HAL routing for the LIVE candidate

**Reviewed by Claude, NOT by Codex.** Jacob asked for this on 2026-12-16 at
22:31Z ("Codex is busy, review the wiring changes for the compound slide
buildout on your own and then flag the work"). Claude wrote the wiring under
review, so this is a self-review, not an independent one. Codex can re-review
it later. Nothing here touched hardware, and config/live is unchanged.

- Subject: config/sim/compound-jog-sim.hal, machine/compound.py, and the
  compound parts of machine/live_backend.py (as merged at 5bc1c9f, R19 in
  agent-sync/claude-gui.md).
- Checked against: config/live/industry-mill-live.ini, config/live/hm2-7i95t.hal,
  config/live/no-panel.hal, config/sim/mill-panel-sim.hal, and the LinuxCNC
  v2.9.6 source (src/emc/motion/axis.c, control.c).
- Evidence: native LinuxCNC 2.9.6 SIM, built from the v2.9.6 tag in the
  review container. tests/sim/test_compound_sim.py 01-06, test_01 (pins) and
  test_29 (HAL lint) pass. The new test 05 fails on the old release code. Earlier at 5bc1c9f, the wheel, E-stop, limit and
  wheel-recovery SIM tests also passed.

## Verdict

**The routing is sound for SIM. Keep compound jog refused in LIVE for now.**
The candidate LIVE profile runs with `PANEL = absent` (no 7I73, `jog-select 0`,
no writer on mpg-x/y/z), so there are no wheels to route. Enable it in LIVE
only when the 7I73 is fitted, with the conditions below. The fixes this review
found are made in the same commit (listed under "Fixed in this review").

## Findings

1. **Count jump absorbed while inhibited: confirmed in the source.** In axis.c
   `axis_jog_abs_pos`, `old_ajog_counts` is updated before the
   `ajog_enable == 0` check, so a count step taken while jog-enable is FALSE
   is discarded, not replayed. The inhibit design holds. It needs teleop
   (homed) mode, because with `!motion_teleop_flag` the axis wheel pins are
   ignored. Compound jog already requires all axes homed.
2. **Soft limits: LinuxCNC `break`s, it does not `continue`.** A wheel increment
   that would pass a limit is dropped, and the loop exits, so the axes after it
   are processed a tick late. If the engine ever sent a target that rounded past
   a limit, one axis would lose counts and the path would bend. **Fixed:** the
   engine now stays 1e-6 in inside the limits, and it checks only the axes that
   move.
3. **Scale duplication.** The GUI computed travel per count from the
   machine/jog.py table, while motion applies the HAL `jog-scale` (mux-gen.00/01
   setp values). If they ever differ, a line keeps its direction but a quarter
   arc becomes a different arc around the wrong centre. **Fixed:** in SIM/LIVE the
   GUI reads `jog-scale` through a new IN pin and uses it. If it differs from the
   table, the session ends with a message.
4. **Lost counts.** Counts can be lost through a disabled jog, a limit, a wheel
   data fault or a scale error. **Fixed (safety net):** at rest, if the engine's
   virtual position is more than 0.001 in from the machine on either routed
   axis, the session ends ("machine is ... off the path").
5. **Wheel recovery / data validity.** The new gate is ANDed after
   `wheel-ready`, so every existing condition (machine on, manual, idle, valid
   knob, E-stop OK, wheel data valid and stable) still applies. The GUI reads the
   pre-gate `jog-enable` and ends the session when it drops. Confirmed by test.
6. **GUI exit (foundation note).** Leaving the inhibit TRUE after exit would
   disable the wheels with no GUI, which conflicts with "no GUI = direct wheels".
   **Fixed:** on close, if a route is active, the GUI hands the axes back with
   jogging held off, waits 20 ms (20 servo periods), then releases the inhibit.
   If no route is active, it just releases. SIM test compound_05 closes the GUI
   mid-session: no jump, and the X wheel jogs X directly afterwards. If the GUI
   crashes instead, the routed axes keep frozen compound counts. Their wheels do
   nothing until the GUI reattaches, which resets the routing under the inhibit.
   That failure is safe because nothing moves.
7. **Thread order.** In SIM, test compound_04 shows the sums and the gate run
   after `wheel-ready` and before `motion-controller`. In LIVE (by reading the
   addf sequence), hm2 read is slot 1 and mill-panel-sim.hal fills slots 2-12, so
   slots 13-16 fall after wheel-ready and before motion-command-handler. 7I73
   counts read by hm2 read reach motion in the same tick. *Observation outside
   R19:* the unpositioned addf lines in mill-panel-sim.hal (debounce, edge, ...)
   land after `hm2_7i95.0.write` in LIVE, one tick late. This is worth Codex's
   look at release.
8. **Axes are not coordinated within a tick.** Each axis has its own teleop
   planner (axis.c), and the GUI writes X and Y counts one after the other at the
   20 Hz poll. Endpoints are exact, but between polls the tool can stray from the
   line or arc by up to one poll's travel. At throw 4 (0.1 in/count) that can be
   large. **Recommendation for LIVE:** limit compound jog to throws 1-3, or cap
   the counts per poll. **Decided by Jacob (2026-12-16 22:43Z): throws 1-3 on
   the real machine.** Built: `LIVE_MAX_THROW = 3` in machine/compound.py;
   LIVE refuses throw 4 ("compound jog runs on knob throws 1-3"). SIM keeps 1-4.
9. **Exact arithmetic.** scaled_s32_sums computes doubles and casts to s32.
   With scales of exactly 0, 1 and -1 and counts below 2^31, the result is exact.
   The scale pins default to 1.0, so the file `sets` each gain and cancel signal
   to 0 explicitly. HAL lint is clean.

10. **Inhibit released too early (found by the SIM tester thread, 22:35Z).**
   LiveBackend released `compound-jog-inhibit` on the very next poll after a
   route switch, with no time check. Two polls back to back can come inside
   one servo period, so axis.c may never see the inhibit, and the count jump
   becomes motion. The tester saw X jump 0.054 in, and compound_02 fail after
   compound_01 in the same run. Fixed: the release now waits
   `COMPOUND_SETTLE_S` = 0.05 s by the clock (50 servo periods) at attach, at
   every route switch and on close. The engine stays "arming" while
   `compound_settling()` is true, so it writes no counts that would be absorbed.

## Conditions before LIVE use

- The 7I73 is fitted, and its MPG count pins are verified as s32 counts that
  extend across the 8-bit hardware delta (hm2 sserial). Net them to mpg-x/y/z
  in the panel HAL.
- Load the same file (rename it compound-jog.hal) from the LIVE INI after
  ../sim/mill-panel-sim.hal. Then drop the LIVE refusal in
  LiveBackend.compound_unavailable_reason.
- Finding 8 decided and built: throws 1-3 only in LIVE.
- First run on the machine: air cuts only, throw 1-2, watching the position
  view against the scales.

## Fixed in this review (same commit)

- machine/compound.py: LIMIT_MARGIN_IN, a limit check on the moving axes only,
  the drift check, and use of the HAL jog scale with a mismatch stop.
- machine/interface.py: `MachineBackend.jog_scale_in()` (None by default).
- machine/live_backend.py: `jog-scale` IN pin in COMPOUND_PINS, release of the
  inhibit on close after handing the axes back, and a refusal when the panel is
  absent. Finding 10: time-based inhibit release (`COMPOUND_SETTLE_S`) and
  `compound_settling()` (also on MachineBackend, False by default).
- Tests: tests/backend/test_compound.py (+4), tests/sim/test_compound_sim.py
  (+3: thread order, back-to-back polls after a switch, GUI exit mid-session,
  which runs last because it closes the shared backend).
