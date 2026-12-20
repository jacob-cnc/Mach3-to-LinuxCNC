# Dry-run readiness: controller design

Status: design for review, 2026-12-20. Owner: Claude (lead thread). Scope: take the
mill GUI on this branch from "SIM only, LIVE Start refused" to a supervised **air
cut on the real 3040** of a program sent from Conversational Mill. Not a cutting
release. Hardware gates in [STATUS.md on main](https://github.com/jacob-cnc/Mach3-to-LinuxCNC/blob/main/STATUS.md)
still apply: nothing here claims a physical check.

## 1. Where we start

The GUI already has most of the machinery. This design fills the gaps, it does not
replace anything.

| Exists (this branch) | Gap for an air cut |
| --- | --- |
| CAM link v1 (`gui/cam_link.py`, vendored `convmill/link`): snapshot, open_for_review, focus; digest recheck, busy and unsaved-edit refusal | None needed. Link stays review-only |
| Edit review, `ProgramGate`: content-addressed load, interpreter + subset Check, identity recheck at Start | LIVE Start is refused outright (`program_gate.py`) |
| Tool table editor, M6 prompt and confirm, touch-off, work offset editor, probing | Nothing records **which** tools and offsets were actually set up for this job |
| Guided resume (`machine/resume.py`) | Fine for recovery after an abort |
| LIVE HAL (`config/live/`) with E04B scales and PID | M3 with `spindle-qualified` unwritten trips the E-stop chain, so any CAM program E-stops at its first M3. No dry-run path |

## 2. Responsibilities (same split as the lathe pair)

| Conversational Mill (CAM) | Mill controller (this GUI) | LinuxCNC / HAL |
| --- | --- | --- |
| Job, toolpaths, post, NGC with `CAM_TOOL_V1`, (MSG) before M6, M2 | Owns tool table, measured lengths, work offsets, load, check, Start | Executes, enforces limits, E-stop chain, watchdog |
| Reads the mill's tool table from the snapshot; never writes it | Decides readiness from **executable** words, never from comments | Holds the spindle off in dry run, in real time |
| Send to Edit only. Never loads or starts | Edit, Load and Start stay three separate operator actions | Physical Start/Pause on the 7I95T |

`CAM_TOOL_V1` lines are advisory: a diameter or kind difference is shown, never
blocks (lathe A11 rule). Handwritten NGC works with no CAM annotations at all.

## 3. Operator flow

1. **Send from CAM.** CAM generates, then Send to Edit. Mill rechecks digest,
   target, subset; operator accepts; file opens in Edit. (Exists.)
2. **Review.** Edit preview and bounds. Load copies the bytes to a read-only
   snapshot. Check runs the interpreter on that snapshot. (Exists.)
3. **Setup panel (new).** Run tab shows the program's **required tools**
   (`T n M6`, `M61 Q`, `G43 H`) and **work systems** (`G54`..`G59.3`, X, Y and Z)
   with a state per row: *set* (method and time), *confirmed for this load*,
   *changed outside the GUI*, *not recorded*, *missing from table*. CAM tool records appear beside each tool
   as advisory differences.
4. **Touch off / set offsets.** Existing Offsets, Tools and Probing tabs. Every
   successful setup command is recorded in the setup ledger (section 5).
5. **Dry run (new).** Operator arms *Dry run* on the Run tab: Z lift (default
   1.000 in, see Q2), spindle inhibited. The GUI raises Z of every work system the
   program uses by the lift and the normal Check reruns on the lifted setup. Start on the panel runs it. A red **DRY RUN +1.000 Z, SPINDLE OFF** band
   stays on the ribbon for the whole run.
6. **Run (cutting).** Not released by this work. LIVE without dry run stays refused.
7. **Recover.** Pause, Resume, Abort, guided resume (exists). Program end, abort
   or E-stop ends the dry run: the GUI restores the original offsets and the
   spindle inhibit drops. It never re-arms itself.

## 4. LIVE Start rule

A LIVE Start is dispatched only when **all** of these hold at dispatch time
(rechecked, not cached):

1. Existing `validate_start` and `ProgramGate` conditions: fresh data, homed,
   idle, loaded through the GUI, current Check pass for this identity.
2. Dry run armed: HAL reports the spindle inhibit applied (`dry-run-active`), and
   every work system the program uses reads back at its original Z plus the lift.
   GUI intent alone never counts.
3. Readiness has no blocking rows: every required tool is in the table; every
   required tool length and work-system axis is *set* and unchanged, or the
   operator confirmed it on this load. No G92 offset is active. A confirmation is tied to the load
   identity and the value it saw: any change clears it.
4. The Check pass was made on the lifted offsets, so the lifted bounds are
   inside the soft limits. `G53 Z` retracts are machine moves and are unaffected.

## 5. Setup ledger (new, `machine/setup_ledger.py`)

LinuxCNC cannot tell "G54 Z is 0 because I set it" from "never set". The ledger
listens to the backend's command log (`add_log_listener`) and records each
successful touch-off, work-offset write, tool write and probe result as
`{what, value, method, time, session}`. It persists to a JSON file beside the
var file. Readiness compares each record with the live value: equal within
1e-6 in means *unchanged*, different means *changed outside the GUI*. Zero is a
valid value; only the absence of a record is "not recorded". A record never
moves the machine and never writes LinuxCNC. While a dry run is armed the
ledger records nothing: a touch-off then would capture a lifted value, and
the restore writes the originals back anyway.

The LIVE rule lives in `gui/job_setup.py` and is attached to `ProgramGate`
as a hook; without it LIVE stays refused. SIM applies the same rule while a dry
run is armed, so the whole flow can be rehearsed in SIM.

## 6. Dry run: lift and spindle inhibit

- **Z lift** is a temporary work-offset shift (`machine/dry_run.py`). Arming
  writes Z + lift to each work system the program uses, through the normal
  `set_work_offset`, and first persists the originals in a restore record
  beside the setup ledger. Ending the dry run writes the originals back and
  deletes the record. If the GUI starts and finds a record, it shows
  **Dry-run offsets still applied** and refuses Check, Start and setup edits until
  the operator restores them. The ledger ignores these writes, so they never
  count as setup. Why not LinuxCNC external offsets: the 2.9 docs say an axis
  carrying an eoffset that reaches a soft limit stops without deceleration, and
  every CAM program retracts with `G53 G0 Z0` to the Z max limit.
- **Spindle inhibit** (W1, HAL): `set_dry_run(True)` writes a request; HAL
  latches it on the rising edge while the machine is on and reports
  `dry-run-active` on the next poll. While active, `spindle-run` is held false and
  the `spindle-command-ok` E-stop trip on M3 is suppressed. It only ever forces
  outputs **off**. E-stop and machine off drop it in HAL and it never re-arms
  itself. Program end and abort do not drop it: the GUI disarms, and only once
  the spindle command reads off, because disarming with M3 still commanded brings
  the trip back. If the GUI dies, its HAL component stays loaded and the inhibit
  stays on (safe) until E-stop or machine off.
- SIM gets the same nets so the whole flow is rehearsed before the mill.

## 7. Failure thought experiments

| Case | What happens |
| --- | --- |
| Stale program: CAM regenerated after Send | CAM offer has the old digest: rejected `stale`. A file changed after Load: Start runs the snapshot that was checked, Edit shows the disk file differs |
| Tool mismatch: program needs T5, table lacks it | Blocking row, Start refused with "T5 not in tool table". CAM says D0.15, table D0.125: advisory row only |
| T3 length edited in the .tbl outside the GUI | Ledger value differs: *changed outside the GUI*, needs re-touch or confirm |
| Offsets not set: program uses G55, never touched | *Not recorded*: blocks until set or confirmed for this load |
| Link drop mid-job | No effect on motion. Link status shows offline; CAM keeps its drafts; reconnect sends a fresh snapshot, no replay |
| E-stop mid air cut | HAL chain drops enables and the spindle inhibit. Program aborted, Check pass invalidated. The GUI restores the original offsets once the controller accepts MDI again; until then the band reads **offsets still lifted** |
| Feed hold (panel Pause) and resume | Existing pause path. Dry run stays armed while paused. Offsets are never written while a program is active |
| GUI crash mid run | LinuxCNC keeps running with the lifted offsets and the inhibit stays latched (the dead component's pin keeps its value). Operator uses Pause or E-stop. A GUI cannot reattach to a running LinuxCNC (duplicate `mill-gui` component, existing limitation), so restart LinuxCNC; the restore record then forces the offsets back before anything else |
| Lift too large for Z travel | The Check on the lifted offsets fails with the bound and the limit |
| Operator changes lift after Check | Offsets change, so the setup revision changes: Check is stale, Start refused |

## 8. Module plan and workstreams

| ID | Owner | Files | Contract |
| --- | --- | --- | --- |
| W0 | Lead | `.github/workflows/pr-checks.yml` | Focused offline tests on every PR to `claude/mill-gui-foundation` |
| W1 | Thread | `config/live/*`, `config/sim/*`, dry-run pins in `machine/live_backend.py`, mock in `machine/mock_backend.py`, SIM tests | `backend.set_dry_run(on)`; snapshot `dry_run: DryRunState(available, active, spindle_inhibited)` |
| W2 | Thread | `machine/cam_tools.py`, `gui/components/program_tools.py` | `parse_cam_tools(text)`, `compare(cam_tools, table)`; widget fed rows by the Run tab |
| W3 | Thread | `docs/dry-run-checklist.md`, live INI and HAL review against Review K on main | Checklist and a list of HAL/INI differences, no motion changes beyond W1 |
| Core | Lead | `machine/readiness.py`, `machine/setup_ledger.py`, `machine/dry_run.py`, `gui/program_gate.py`, Run tab and ribbon | Section 4 rule |

Integration branch: `claude/mill-gui-foundation` (the app's line of history; main
holds the drawings). Each workstream merges by PR once checks pass.

## 9. Defaults chosen, questions for Jacob

- **Q1 Repository.** Kept the controller on this branch. A separate
  `Industry-Mill-Controller` repo would mirror the lathe pair, but this session
  cannot create repositories. Default: stay here.
- **Q2 Z lift.** Default 1.000 in above the program, range 0.25 to 2.5 in.
  Z travel is 3.0 in in the LIVE INI, so deep programs may need a smaller lift.
- **Q3 Spindle during the air cut.** Default inhibited (SPINX1A direction and
  F05 evidence are open). Spinning it needs `spindle-qualified` evidence first.
- **Q4 Unknown offsets.** Default: block until set or confirmed per load.
- **Q5 Feed during the air cut.** Default: program feeds, panel feed override as
  wired. Should the first run cap rapids lower via the rapid selector?
- **Q6 Open or closed loop for the first air cut** (live-config-review A2/A3).
  Default: open loop, scales on Diagnostics only.
- **Q7 Positioning without the 7I73 panel.** The live profile has no wheels and the
  GUI has no screen jog, so touch-off positioning uses the Manual tab MDI line
  (for example `G91 G1 Z-0.010 F2`). Default: MDI only. A screen step-jog is a
  small follow-up if wanted.
