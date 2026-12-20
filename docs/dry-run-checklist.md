# First air cut: operator checklist

One page, for the first dry run (air cut) on the 3040. Print it and tick each box.
It assumes the [dry-run design](dry-run-design.md) is built and the blockers in the [live config review](live-config-review.md) (section A) and its hardware gates (section D) are closed.
**Stop at any box that fails.** Press E-stop first and diagnose second.

Defaults used here: Z lift **+1.000 in**, spindle **inhibited**, rapids **25 %**, feed override **100 %** (design Q2, Q3, Q5).

## Before power

- [ ] 1. **Table clear.** No vise jaws, clamps or stock higher than the lowest program Z plus the 1.000 in lift. If unsure, run with an empty table.
- [ ] 2. **VFD run contact open.** E05B K1 is unwired (HOLD), so the spindle cannot start. Spindle pump off. Coolant off.
- [ ] 3. **Z supported or proven to hold.** Z drives may not hold the head when power drops (E04 note). Block the head before the first E-stop test until Z holding is proven.
- [ ] 4. **Hand on the cabinet E-stop** for every motion step below. A second person at the E-stop is better.

## Power-up and E-stop test

- [ ] 5. Power the cabinet, then the PC. Start LinuxCNC with the live profile and the GUI (`./launch_gui.sh live --confirm-live`). The ribbon shows **LIVE**, **E-stop** and **not homed**.
- [ ] 6. **E-stop test (drives powered, no motion).** Reset, then Machine On. Press the cabinet E-stop: the ribbon shows E-stop within a second, the drives lose power (motors go soft, or listen for the drive relay), and Machine On is refused until Reset. Repeat once with the **GUI E-STOP** button.
- [ ] 7. **Switch check.** Diagnostics, I/O register: press X+, Y+ and Z+ switches by hand. Each shows tripped, and only its own axis. Pull a connector: it shows tripped too (NC wiring).

## Home, direction and scale

There is no screen jog and no panel yet (`no-panel.hal`), so homing is the first motion and MDI is used after it.

- [ ] 8. **Home All, watching direction.** Z homes first and must move **up** toward its switch. Then X and Y move together toward their + switches. If any axis moves away from its switch, **press E-stop at once**: there is no minus switch to stop it. Fix that axis's sign in the INI (negative `STEP_SCALE`) and restart.
- [ ] 9. Each axis stops at its switch, backs off, and finishes 0.05 in inside it. The ribbon shows **homed**.
- [ ] 10. **Scale check.** Dial indicator on each axis in turn. Manual tab MDI: `G91 G1 X-1.000 F10` (then Y, then Z, then `G90`). The indicator reads 1.000 ± 0.005 in. A reading near 0.2 or 5 means the screw lead or microstep setting is wrong (`STEP_SCALE`).
- [ ] 11. **Minus-end clearance.** MDI `G53 G1` slowly to 0.25 in from each minus soft limit (for example `G53 G1 X0.25 F20`). Check by eye that the hard stop is still clear. The soft limits are the only protection at that end.

## Tools, offsets and program

- [ ] 12. **Tool table.** Tools tab: every tool the program calls is in the table with a measured length (no placeholder T1 at 1.000 in). Save.
- [ ] 13. **Touch off.** Offsets tab: set G54 (or the program's work system) X, Y and Z. For an empty table, touch Z on a gauge block on the table and note it.
- [ ] 14. **Send from CAM.** In Conversational Mill: Generate, then Send to Edit. The mill shows the offer. Accept. The file opens in Edit. It does **not** load or run by itself.
- [ ] 15. **Review.** In Edit, check the preview and the bounds against the stock and the table. Each M6 has a (MSG) and the program ends with M2. Press **Load to controller**.
- [ ] 16. **Setup panel.** Run tab: every required tool and work-system row reads *set* or *confirmed*. Set any *not recorded* or *changed* row, or select it and press **Confirm selected** if its value is right. A *missing* tool must be added to the tool table. The CAM record column is advice only.

## Arm and run

- [ ] 17. **Arm dry run** on the Run tab: lift 1.000 in. The ribbon shows the red **DRY RUN +1.000 Z, SPINDLE OFF** band. The Offsets tab shows each used work system's Z raised by 1.000 in. Press **Check**: it passes with the lifted bounds inside the soft limits.
- [ ] 18. **Start** with the panel Cycle Start button. Watch the first rapid: the tool should stay 1.000 in above every programmed Z.
- [ ] 19. **Tool change.** At each M6 the GUI shows the (MSG) and waits. Change or mime the change, then press **Tool is in: continue**.
- [ ] 20. **Pause and resume.** Press panel Cycle Pause mid-move: motion stops, the ribbon shows **Paused**, the band stays red. Press Cycle Start: motion resumes from where it stopped.
- [ ] 21. **Abort.** On a second run, press **Abort** mid-program. Motion stops, the program resets, the original work offsets are written back and dry run **disarms** (red band gone). It must be re-armed before the next Start.
- [ ] 22. **Program end.** M2 completes, the original work offsets come back, dry run disarms, the band goes.

## E-stop recovery (do once during a run)

- [ ] 23. Press the cabinet E-stop mid-move. Motion stops, the drives lose power, the program aborts and HAL drops the spindle inhibit. The band reads **offsets still lifted** until Machine On, then the GUI restores the original offsets.
- [ ] 24. Release the E-stop. Reset, Machine On. If an axis may have moved while unpowered (Z drop), **Home All** again. Re-arm dry run, press Check, and use **Run from line** to resume, or restart the program.

## Record

- [ ] 25. Note the date, GUI commit, program name and digest, any box that failed and why. Add it to the project notes. Do not cut with the spindle until the spindle gates (config review B6, B10, B12) are closed.
