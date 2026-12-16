# Mill 3040 | Offline setup rehearsal

These values belong to the mock only. Keep the executable with its bundled files. Open **Open Offline.cmd**. Check for **OFFLINE MOCK** and inches before continuing. The included demo.png is a separate staged example.

1. In a new offline session, reset the simulated E-stop, turn on mock power and select Home All. Wait for completion. In MACHINE coordinates expect X 15.5, Y 11.5 and Z 0 inches. Switch back to WORK.
2. In Tools select T2 before entering dimensions. Check both fields and the comment. Preview 83 can carry values over from T1. [Proposal 90](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/063b173194e4ba06f141ee217cdf995f4e4483a0) starts unused numbers with zero dimensions and a blank comment. Enter diameter 0.125 in and Z length 0.625 in, or 3.175 and 15.875 in MM mode. Save T2 and verify the table row. These are mock setup values, separate from the CAM comparison plate.
3. Request T1 and confirm the matching tool prompt. Check the active tool and 1 inch length. In Offsets select and activate G55. Verify the active work system before touching off.
4. On Manual set X, Y and Z to zero using the three touch-off controls. Expect WORK XYZ zero and unchanged MACHINE coordinates. Record the G55 row.
5. Request T2 and abort before confirmation. Check that the pending request clears, T1 remains selected and the work offsets are unchanged. Do not reuse a previous confirmation.
6. Request T2 again and confirm the new prompt. Expect WORK Z +0.375 inch or +9.525 mm. The shorter tool changes the displayed work position. MACHINE coordinates and the G55 row stay fixed.
7. With optional devices absent, probe and setter controls stay unavailable. Both pumps are manual. No pump command is needed here.

If a check differs, stop the rehearsal and preserve the Diagnostics log, display units, active tool, work system and last request ID. Close the mock when finished. Its setup is temporary. Closing a window cannot establish physical machine state.
