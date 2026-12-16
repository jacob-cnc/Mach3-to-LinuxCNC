# Mill 3040 | Offline setup rehearsal

These values belong to the mock only. Keep the executable with its bundled files. Open **Open Offline.cmd**. Check for **OFFLINE MOCK** and inches before continuing. The included demo.png is a separate staged example.

## Finding controls in the offline preview

- **Manual** holds setup controls. Click a section title to fold or reopen it. Homing folds after all axes home. It opens again if an axis loses home or reaches a limit. Spindle has its own section. On Manual, the active handwheel mode has a solid bright border. A dashed amber border marks a pending change until all axes stop. F12 identifies the two buttons as M5 and M9.
- **Handwheels** in preview 239 still shows counts. In GUI revision dd09ed3, look under Diagnostics for raw counts. Hover over a dot on Manual for the state word. Moving reflects axis motion, so the dot alone cannot tell you which input caused it. If a velocity reads `--`, check the message beneath the wheels before interpreting it as zero.
- **Run** shows the Start and Pause indicators, the Start result, single block and the feed, spindle and rapid overrides. Compare requested and applied values below the toolpath.
- **Top ribbon** shows the active work coordinate system and commanded spindle state. During step 3 look for G55. The RPM display does not measure spindle speed.

## Rehearse a setup

1. In a new offline session, reset the simulated E-stop, turn on mock power and select Home All. Wait for completion. In MACHINE coordinates expect X 15.5, Y 11.5 and Z 0 inches. Switch back to WORK.
2. In Tools select T2 before entering dimensions. Check both fields and the comment. For an unused number expect zero dimensions and a blank comment. Enter diameter 0.125 in and Z length 0.625 in, or 3.175 and 15.875 in MM mode. Save T2 and verify the table row. These are mock setup values, separate from the CAM comparison plate.
3. Request T1 and confirm the matching tool prompt. Check the active tool and 1 inch length. In Offsets select and activate G55. Verify the active work system before touching off.
4. On Manual set X, Y and Z to zero using the three touch-off controls. Expect WORK XYZ zero and unchanged MACHINE coordinates. Record the G55 row.
5. Request T2 and abort before confirmation. Check that the pending request clears, T1 remains selected and the work offsets are unchanged. Do not reuse a previous confirmation.
6. Request T2 again and confirm the new prompt. Expect WORK Z +0.375 inch or +9.525 mm. The shorter tool changes the displayed work position. MACHINE coordinates and the G55 row stay fixed.
7. With optional devices absent, probe and setter controls stay unavailable. Both pumps are manual. No pump command is needed here.

If a check differs, stop the rehearsal and preserve the Diagnostics log, display units, active tool, work system and last request ID. Close the mock when finished. Its setup is temporary. Closing a window cannot establish physical machine state.
