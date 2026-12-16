# P10 operator and maintenance checklist

**Draft for review.** This checklist covers records, offline rehearsal and handoff. Physical commissioning and owner release remain open. The approved site procedures for machine startup, shutdown, emergency response and service isolation must be identified before use. Keep this page with the [operator workflow](operator-workflow.md) and [recovery guide](offline-recovery.md).

## Shift record

Record date, operator, machine ID, released revision, job ID, setup revision and open exceptions on a private copy. For each line mark pass, fail or pending and attach the evidence reference. An unresolved item goes to the owner with the last confirmed state.

| When | Operator check | What to retain |
| --- | --- | --- |
| Before startup | Confirm the approved machine and display profiles, correct revision, current inspection dates and disposition of prior exceptions. Identify the site emergency procedure and responsible contact. | Profile IDs, prior shift record, procedure revision |
| At display startup | Identify offline, SIM or live mode. Confirm fresh status, expected inch display, and independent agreement on reference state, tool, active work system and compensation. | Mode and connection status, discrepancies |
| At each setup or revision | Compare the reviewed job digest with the loaded copy. Check source units, tool and fixture records, offsets and preview. Record both pumps as manual. Keep each prior revision separate. | Job hash, tool list, work system, check result |
| After interruption | Preserve the event log and last known state. Use the recovery procedure below. Record the outcome of each uncertain command before deciding on a restart. | Request ID, timing, command result, independent observations |
| At shutdown | Follow approved site shutdown. Record independent confirmation of final machine state and the status of each manual pump. Save exceptions, changed setup data and inspection results before closing the display. | Shift end time, unresolved items, backup ID and next owner |

**Emergency or unknown state.** Follow the approved site emergency procedure immediately. Evidence collection comes later. A lost display, a closed window or an absent message cannot confirm that the machine stopped. Escalate to the site lead and responsible maintainer. Record the incident using the [operator handoff](offline-recovery.md#operator-handoff). Do not retry an uncertain command or restore a pending approval.

## Inspection and recalibration schedule

These are proposed review points. The owner and qualified maintainer must set calendar or operating-hour limits using the installed equipment documentation, measured baseline and duty cycle. Record each accepted interval, its source, the last inspection, next due date or hour reading and responsible person. Leave unsupported limits pending.

| Proposed interval or trigger | Maintainer review | Evidence to renew |
| --- | --- | --- |
| Each shift and after a reported abnormal event | Review fault history, overdue inspections, outstanding deviations and changes since the accepted baseline. | Shift record and exception disposition |
| Each tool, holder, workholding or datum change | Identify affected tool length, work zero and clearance records. Re-establish affected references under the approved setup procedure. | Tool and offset revision, independent setup check |
| After a collision, loss of reference, unexplained drift, axis service or a change to scaling or homing | Suspend reliance on affected calibration. Compare the original and new baseline and determine which geometry and motion checks must be repeated. | P6 axis evidence and [P9 measurements](measurement-record.md), including failed runs |
| After probe or setter relocation, stylus change or a failed reference check | Requalify the affected device and its datum before accepting measurements from it. Keep absent devices outside the qualification claim. | Calibration ID, reference artifact, uncertainty and result |
| Each software, firmware, wiring or configuration revision | Combine all applicable rows in the [retest matrix](release-inventory.md#p103-change-ownership-and-retest). | Reviewed changes, affected tests, release decision |
| At the approved service interval | Review the installed component schedule for lubrication, cooling, mechanical wear, electrical inspection and instrument calibration. Record actual findings and revised due dates. | Component ID, manual revision, date or hours, result, reviewer |

## Service access and recovery

1. Identify the service owner, approved work scope and site isolation procedure. Physical access belongs to qualified personnel. Use the [survey](hardware/survey.md) and [drawing index](hardware/schematics/README.md) to identify affected equipment. Record discrepancies between the drawings and installed labels before revising records.
2. Before a change, preserve the last accepted configuration and a separate dated copy of the current state. Retain controller image, OS and runtime versions, INI and HAL files, firmware identity, parameter file, tool table, calibration, job revisions, drawings and logs privately. Record the source, timestamp and SHA-256 for each artifact. Keep credentials and private paths out of public handoffs.
3. After service, record the as-found and as-left state, changed identifiers, work performed, outstanding exceptions and reviewer. Update drawings and the wiring legend together. Preserve both the original and replacement records.
4. Verify each backup independently on isolated storage. Follow the [restore rehearsal](offline-recovery.md#maintainer-rehearsal) and retain its output. A Git source archive excludes machine setup and private backup data. Reconcile those separately before any release decision.
5. Require the applicable retests and independent confirmation of machine state. Record owner disposition and rollback revision. A failed or partial restore remains open, with the failed evidence preserved.

## Private handoff fields

| Record | Value to enter |
| --- | --- |
| Site controls | Procedure IDs and revisions for startup, shutdown, emergency response and isolation, contact and escalation route |
| Inspection | Component, accepted interval and source, last and next due date or meter reading |
| Service | Change ID, responsible person, original and replacement revisions, affected drawings and calibration IDs |
| Recovery | Two backup references, independent digest record, isolated restore result and retained logs |
| Disposition | Open exceptions, affected retest rows, rollback target, reviewer and owner decision with date |
