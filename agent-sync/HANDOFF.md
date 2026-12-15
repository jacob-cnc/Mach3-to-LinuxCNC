# Handoff notes

### 2026-12-14 - Open-source CAM evaluation

- **Scope** - Reuse existing programming software. Retain control-side G-code editing and require programming-side editing if separate.
- **Evidence** - Industry CAM contains reusable editor components in gui/edit_tab.py. Mill compatibility still needs testing.
- **Open** - No CAM candidate or integration model is selected. PureCutCNC is one research lead among several.
- **Next step** - Use the [comparison criteria](../PROJECT_PLAN.md#programming-and-g-code-editing) in P4.6–P4.7. Keep P0 recovery work first.

### 2026-12-14 - Integration roadmap and inch-first controls

- **Changes** - Expanded [P0–P10](../PROJECT_PLAN.md#execution-rules) with software boundaries, Mesa reservations, cabinet sheets E00–E07 and full operator workflow tests.
- **Decision** - Default the GUI to inches and support metric display and entry. Use inch-native backends and profiles. Keep program units independent of display mode.
- **Verified** - The older mill prototype already has gui/unit_state.py, an inch-based simulator, machine/ backends and Manual tab tests. Review these selectively. Its older Mesa assumptions remain superseded.
- **Next step** - Begin P0 inventory and identify a reference job. In parallel, review the prototype and define the [unit tests](../PROJECT_PLAN.md#inch-and-metric-behavior). No pin map, drawing or implementation has been released.

### 2026-12-14 - Hardware audit reconciliation - after 9d14933

- **Changes** - [Reconciled the audit](../PROJECT_PLAN.md#hardware-audit-reconciliation) from Claude's separate branch. The purchased Mesa pair supersedes the November 7I96S/7I85S decision.
- **Verified** - Corrected the illustrative pulse demand to 40 kHz. Checked Mesa terminal polarity and SPINX1A enable logic and current limits in the manuals. Firmware routing is audit-reported only.
- **Open questions** - Confirm spindle direction requirements, enable design, VFD interface margin, supply capacity and exact drive data. No phase was signed off.
- **Next step** - Preserve Mach3 and VFD settings. Obtain unobstructed plates, supply inventory and axis-labelled DIP records before component selection. Keep the audit and older GUI branch separate from production configuration.

### 2026-12-14 - Conversion roadmap and Industry CAM reuse

- **Changes** - Added the [project plan](../PROJECT_PLAN.md) and linked it from the README. The proposed industry-mill configuration keeps the donor GUI layout, backend separation and naming conventions. AXIS commissioning precedes live GUI qualification.
- **Verified** - Reviewed the mill repository at 61990f8, including all ten photos and the OEM transcription. Compared Industry CAM at ff97050 against its actual INI, HAL and GUI sources. Its commissioning INI loads the shared main HAL. The lathe pin map, feedback loops and turning logic are excluded.
- **Open questions** - No physical checks were performed. Confirm recovery media, target tolerances, driver assignments, PWM firmware and VFD mode. Reconcile any incoming hardware audit before accepting P1 or P2. The earlier firmware question remains open.
- **Next step** - Start [P0](../PROJECT_PLAN.md#p0-preserve-a-recoverable-baseline) with the owner. Inventory the active Mach3 files and VFD settings privately, verify recovery copies and record a sanitized manifest. Leave commissioning boxes open until evidence is available.

### 2026-12-14 - Mesa hardware selected

- **Changes** - The owner purchased the Mesa 7I95T and SPINX1A. The [intended architecture](../README.md#intended-architecture) retains the existing stepper drives, motors, VFD and spindle.
- **Verified** - The [photo index](../docs/hardware/photos/README.md) covers the controller, three drives, one motor nameplate and the VFD. The repository has no validated LinuxCNC configuration or terminal map.
- **Open questions** - Which 7I95T firmware provides hardware PWM alongside three step generators? Which pins will carry PWM, enable and direction? The VFD input mode and driver-to-axis assignments still need confirmation.
- **Next step** - Compare the 7I95T firmware pinout with the [Mesa manuals](../README.md#project-references). Record the firmware filename, PWM channel, connector pins and three available step generators. Label the mapping as proposed until checked against the actual board.

Before changing hardware, preserve the working Mach3 profile and VFD settings. Track physical checks in the [commissioning checklist](../commissioning/README.md).
