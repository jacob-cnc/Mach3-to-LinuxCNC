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
| Reads the mill's tool table from the snapshot; never writes it | Decides readiness from **executable** words, never from comments | Applies the dry-run Z lift and spindle inhibit in real time |
| Send to Edit only. Never loads or starts | Edit, Load and Start stay three separate operator actions | Physical Start/Pause on the 7I95T |

`CAM_TOOL_V1` lines are advisory: a diameter or kind difference is shown, never
blocks (lathe A11 rule). Handwritten NGC works with no CAM annotations at all.

## 3. Operator flow

1. **Send from CAM.** CAM generates, then Send to Edit. Mill rechecks digest,
   target, subset; operator accepts; file opens in Edit. (Exists.)
2. **Review.** Edit preview and bounds. Load copies the bytes to a read-only
   snapshot. Check runs the interpreter on that snapshot. (Exists.)
3. **Setup panel (new).** Run tab shows the program's **required tools**
   (`T n M6`, `M61 Q`, `G43 H`) and **work systems** (`G54`..`G59.3`) with a state
   per row: *set this job*, *set earlier, unchanged*, *changed outside the GUI*,
   *not recorded*, *missing from table*. CAM tool records appear beside each tool
   as advisory differences.
4. **Touch off / set offsets.** Existing Offsets, Tools and Probing tabs. Every
   successful setup command is recorded in the setup ledger (section 5).
5. **Dry run (new).** Operator arms *Dry run* on the Run tab: Z lift (default
   1.000 in, see Q2), spindle inhibited. Check reruns with the lift applied to the
   bounds. Start on the panel runs it. A red **DRY RUN +1.000 Z, SPINDLE OFF** band
   stays on the ribbon for the whole run.
6. **Run (cutting).** Not released by this work. LIVE without dry run stays refused.
7. **Recover.** Pause, Resume, Abort, guided resume (exists). Any E-stop, abort or
   program end disarms dry run; it never re-arms itself.

## 4. LIVE Start rule

A LIVE Start is dispatched only when **all** of these hold at dispatch time
(rechecked, not cached):

1. Existing `validate_start` and `ProgramGate` conditions: fresh data, homed,
   idle, loaded through the GUI, current Check pass for this identity.
2. Dry run armed **and** HAL reports it applied (`dry-run-active` true, lift equal
   to the requested lift, spindle inhibit true). GUI intent alone never counts.
3. Readiness has no blocking rows: every required tool is in the table; every
   required tool and work system is *set this job* or *set earlier, unchanged*, or
   the operator confirmed it on this load. A confirmation is tied to the load
   identity and the value it saw: any change clears it.
4. Lifted bounds fit inside the soft limits, except standalone `G53 Z` moves to
   the top, which the external offset clamps (to be verified in SIM, W1).

## 5. Setup ledger (new, `machine/setup_ledger.py`)

LinuxCNC cannot tell "G54 Z is 0 because I set it" from "never set". The ledger
listens to the backend's command log (`add_log_listener`) and records each
successful touch-off, work-offset write, tool write and probe result as
`{what, value, method, time, session}`. It persists to a JSON file beside the
var file. Readiness compares each record with the live value: equal within
1e-6 in means *unchanged*, different means *changed outside the GUI*. Zero is a
valid value; only the absence of a record is "not recorded". A record never
moves the machine and never writes LinuxCNC.

## 6. Dry run in HAL (W1)

- **Z lift** uses LinuxCNC external offsets on Z (`axis.z.eoffset*`,
  `[AXIS_Z]OFFSET_AV_RATIO`). It shifts motion without touching the program,
  the work offsets or the ledger, and HAL clears it on machine off. The GUI writes
  the requested counts; HAL reports the applied offset back.
- **Spindle inhibit**: while `dry-run-active`, `spindle-run` is held false and the
  `spindle-command-ok` E-stop trip on M3 is suppressed. Inhibit only ever forces
  outputs **off**; a GUI fault or exit drops `dry-run-active` and the original
  trip comes back.
- SIM gets the same nets so the whole flow is rehearsed before the mill.

## 7. Failure thought experiments

| Case | What happens |
| --- | --- |
| Stale program: CAM regenerated after Send | CAM offer has the old digest: rejected `stale`. A file changed after Load: Start runs the snapshot that was checked, Edit shows the disk file differs |
| Tool mismatch: program needs T5, table lacks it | Blocking row, Start refused with "T5 not in tool table". CAM says D0.15, table D0.125: advisory row only |
| T3 length edited in the .tbl outside the GUI | Ledger value differs: *changed outside the GUI*, needs re-touch or confirm |
| Offsets not set: program uses G55, never touched | *Not recorded*: blocks until set or confirmed for this load |
| Link drop mid-job | No effect on motion. Link status shows offline; CAM keeps its drafts; reconnect sends a fresh snapshot, no replay |
| E-stop mid air cut | HAL chain drops enables and clears the external offset. Program aborted, dry run disarmed, Check pass invalidated. Recovery: reset, home check, re-arm, guided resume |
| Feed hold (panel Pause) and resume | Existing pause path. Dry run stays armed while paused; lift is not changed while paused (refused) |
| GUI crash mid run | LinuxCNC keeps the program and the HAL offset; the inhibit pin from the dead component reads false, so the spindle trip returns. Operator uses Pause or E-stop |
| Lift too large for Z travel | Check fails with the lifted bound and the limit |
| Operator changes lift after Check | Identity includes the lift: Check is stale, Start refused |

## 8. Module plan and workstreams

| ID | Owner | Files | Contract |
| --- | --- | --- | --- |
| W0 | Lead | `.github/workflows/pr-checks.yml` | Focused offline tests on every PR to `claude/mill-gui-foundation` |
| W1 | Thread | `config/live/*`, `config/sim/*`, dry-run pins in `machine/live_backend.py`, mock in `machine/mock_backend.py`, SIM tests | `backend.set_dry_run(on, lift_in)`; snapshot `dry_run: DryRunState(active, lift_in, spindle_inhibited, limited)` |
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
