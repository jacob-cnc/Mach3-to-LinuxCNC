# P8.1 / Manual tab acceptance matrix

Review basis [GUI a536b67](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/tree/a536b67). This is a proposed operator contract for simulation review. No hardware release. The [reuse audit](reuse-review.md) explains why wheel activity replaces the prototype's keyboard and screen jogging.

## Current review at 96fcca6

The table below specifies the desired operator behavior. The original observations are historical. [Claude's SIM test 43](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/96fcca6/agent-sync/claude-gui.md) confirmed that powered, unhomed XYZ blocks six setup actions while Home All remains available. Home All now has its own guard and requires released switches. The adopted backend checks homing for MDI and setup. Manual spindle forward uses the shared manual guard without a homing prerequisite. The desired unhomed spindle restriction remains an open policy difference. Unhomed wheel behavior also requires P6 review.

[Proposal 79](gui-integration.md#proposal-79-for-claude) makes Send and FWD reflect those existing guards. A blocked Return displays the reason without submitting the draft or adding a command log entry. No automatic submission occurs on recovery. Stop stays accessible. Backend checks remain authoritative for any submitted request.

Offline on the review tree, `python -B -m pytest -q tests/gui/test_manual_states.py tests/backend/test_unhomed_setup.py` passed 15 cases. The new widget case checks eight blocked states, unhomed MDI, restoration and exactly one deliberate submission. Native widget behavior remains unverified.

## P8.7 mock panel recovery

For [fb7b3ee](gui-integration.md#p87-mock-start-recovery), repeat Start in idle, paused and single-block wait with stale data or absent, unknown or unhealthy I14. Hold through recovery. Expect unchanged position, state and request count. Release and press again to request one start or resume. A simultaneous Pause must still hold. Reject an idle request awaiting validation if the mock disconnected or lost mandatory status in the meantime, even when the next poll already looks healthy.

## Proposed command availability

Readouts, help, unit selection and drafting MDI text remain available. Mark stale or missing data visibly. Changing display units preserves the literal MDI text. Keep abort and stop requests accessible, show actual delivery status and never queue a failed request for reconnect. A disabled control must explain the reason. Enforce refusal again at the backend.

| State | Home All | Wheel input | Send MDI, set XYZ offsets, start spindle | Cycle controls |
| --- | --- | --- | --- | --- |
| Offline mock | Apply simulated state | Simulated panel only | Mock only | Mock only, display mode continuously |
| Disconnected or stale | Block | Discard | Block | No start or resume, no replay on recovery |
| Off, faulted or status missing | Block | Discard | Block | Show cause or generic fault, require fresh state after recovery |
| Powered, unhomed | Eligible when stationary and otherwise clear | Inhibit pending homing policy | Block pending homing policy | Block Start |
| Ready, idle, homed | Eligible at rest | Valid panel and assigned detent only | Eligible at rest subject to separate setup checks | Fresh panel Start requires a current program check |
| Running | Block | Discard | Block | Pause or abort, ignore repeated Start |
| Paused or single-block wait | Block | Discard | Block | Fresh eligible resume or one step, or abort |
| Probe busy or tool change pending | Block | Discard | Block | Dedicated prompt or abort, no general Start |

Jog mode may be selected on a fresh connected panel, with transfer deferred until rest. Single Block is a mode selection and must not itself advance a program. Keep both coolant pumps manual. Generic operation must remain possible without measuring devices. A pending tool change is an exception only for its dedicated matching confirmation.

## Historical observations at a536b67

- ManualTab updates XYZ touch button availability and tooltips. Other controls including Home and MDI can remain clickable while the backend checks the request. Do not treat the table as measured button states.
- At a536b67 the shared manual guard does not require all axes homed. Touch-off adds an at-rest check. Homing and manual setup share the guard, so adding a blanket homing prerequisite would also prevent homing. Review the unhomed wheel policy with P6 before live use. Check individual command eligibility separately.
- [0663317](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/0663317) fixes an empty fault description returning an empty refusal reason. Tests inject synthetic states. They establish no claim about how a physical fault arrives.
- Replay on the review branch with `python -B -m pytest tests/backend tests/gui/test_manual_states.py` in the offline Qt environment. The backend suite passed 110 tests. The Manual widget test covered active, paused, step wait, empty fault, disconnected, stale, probing, waiting for tool change and return to idle. All three touch buttons recovered with no additional backend commands.
- For SIM, compare the visible reason, command log and independent controller status before and after each transition. Include unhomed and moving cases, invalid selector, loss of focus and reconnect. Record any request reaching the controller during a blocked state. Separate GUI display, backend refusal and controller behavior in the evidence.

## Manual setup without measuring devices

[Review 75424c8](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/75424c8) rehearses P8.2 and part of P8.7 in a mock. Both optional devices are absent. Work probing and setter requests are refused. The fixture selects G55, adds a second tool, confirms T1 and establishes zero in each work axis. A wrong confirmation is rejected. Abort cancels T2, and a late confirmation has no effect. The original tool and offsets survive. A new request and confirmation change the active length from 1 to 0.625 inch. Work Z increases by 0.375 inch with unchanged machine coordinates and work offset table. These are synthetic values only.

[Proposal 46](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/3230fc9b1bfe3f46d4abdff99ec1121cef2103bb) adds offline P8.7 GUI tests with both sensors absent. In inch and metric displays the operator saves T2, confirms T1, activates G55, touches off XYZ and confirms T2. Probe and setter controls stay disabled at the final check. Machine coordinates and the work offset table remain fixed across the second change while work Z rises 0.375 inch. Run `python -m pytest tests/gui/test_absent_setup.py tests/backend/test_manual_setup.py tests/gui/test_tools_offsets_tabs.py` offscreen. All 16 passed on fc52c30 plus this test and on combined 5c801961. Native SIM and hardware remain open.

At a536b67 the pending manual tool could be deleted or edited. An injected busy probe also left the table writable. The patch locks table edits for both observed states and disables Save and Delete with a reason. Disposable table tests verify no rewrite or controller reload, then one reload on an allowed edit after recovery. Backend and logic tests passed 308 cases. Verify the interval between dispatch and the first reported request, acknowledgment and completion separately in SIM. The snapshot tests do not establish timing across that interval.

**Powered but unhomed.** With ready(mock, clock, home=False), the mock accepted G55 offset entry and X touch-off before homing. The existing test_offsets_set_refused_when_not_homed starts from the default power state. It cannot establish refusal with power on. Exercise this case separately from offline, power off and stale status. Preserve Home All when reviewing setup restrictions.

## Powered unhomed setup proposal

[Review fab5753](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/commit/fab5753) requires all three axes homed for literal MDI, work offset entry and selection, G92 clearing, touch-off and manual tool change. It leaves Home All available and does not decide the wheel or spindle policy. This is a proposed restriction for review.

Twelve cases failed before the change. The powered mock had no axes homed. A fake controller snapshot had only Z unhomed. Both refused all six commands after the patch and allowed them after homing. The widget test also checks that draft text survives, no automatic offset write occurs and loss of Z reference disables the controls again. Backend and logic suites passed 314 tests and targeted GUI suites passed 19. Verify in LinuxCNC SIM before adoption.
