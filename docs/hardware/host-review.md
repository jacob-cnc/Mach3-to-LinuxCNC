# P2 host and timing report

**Pending host evidence.** No machine PC, timing target or installed firmware is confirmed here. Keep actual addresses, serial numbers, images and raw logs in the private project archive. Use evidence IDs in shared copies. Complete one report per host and software configuration.

## P2.1 installation

| Record | Value or evidence ID |
|---|---|
| Host ID, CPU, memory, storage, graphics and display arrangement | Pending |
| OS image and digest, release and architecture | Pending |
| Running kernel build, real-time configuration and boot settings | Pending |
| LinuxCNC release, installation source and GUI revision | Pending |
| Supported combination review and reviewer | Pending |
| NIC model, driver, firmware, link settings and dedicated network diagram | Pending |
| Other network interfaces, routing and address conflict review | Pending |
| Private backup image, checksum, recovery media and isolated restore evidence | Pending |
| Installed board identity, firmware and saved report comparison | [Candidate only](firmware.md) |
| Enabled functions, panel mode, simultaneous channel use and outstanding conflicts | [Proposed register](io-register.md) |
| Pulse demand, direction timing and per-axis capacity margin | [Axis worksheet](axis-review.md) |

## P2.3 stress evidence

Record the chosen servo period, deadline and rationale separately. Specify the planned duration and cycle count before examining results. Identify the monitoring method, clock, resolution, counter definitions, coverage and any measurement overhead. Document how motion was independently inhibited for the host review. This worksheet neither configures nor operates equipment.

| Run | Required context | Evidence |
|---|---|---|
| Baseline | Idle load, active channels and starting counters | Pending |
| Representative combined load | GUI workload and display settings, disk activity, network workload, active Mesa channels and simultaneous functions | Pending |
| Repeat after a change | Changed component, matching baseline and repeated combined load | Pending when applicable |

Keep separate ledgers for separate runs. Attach the original timing and communications logs, start and end times, counter deltas, exceptions and reviewer decision. Check for counter resets, wraparound and collection gaps. Preserve failed attempts. A new run cannot erase an earlier failure.

### Offline review of saved intervals

Copy [host-stress.csv](host-stress.csv) privately. Use one row per consecutive interval. Keep one run ID throughout and identify the raw source interval in each evidence ID.

| Column | Meaning |
|---|---|
| first_cycle, cycles | Zero-based index within this run and positive number of scheduled cycles covered |
| max_response_ns | Maximum measured elapsed time from scheduled release to completion of the same servo cycle, in whole nanoseconds |
| missed_deadlines | Count of missed deadlines reported for this interval |
| communication_errors | Communication error events in this interval from the identified counters |
| dropped_samples | Lost timing observations in this interval |

Use interval counts, never cumulative totals. If only jitter or execution time is available, retain that evidence separately and leave this review incomplete. Do not fill unknown values with zero. A summary cannot establish simultaneous load, clock accuracy or completeness of the raw measurements.

From the repository root, substitute the planned values in this command.

~~~sh
python -B tools/host_review.py PRIVATE_LEDGER.csv --deadline-ns DEADLINE_NS --expected-cycles PLANNED_CYCLES
~~~

Exit 2 means unreadable or inconsistent evidence. Exit 1 reports a timing overrun, missed deadline, communications error or lost sample. Exit 0 means the supplied intervals meet the numerical check only. A maximum equal to the deadline has zero margin. Record that explicitly for review. Compare the actual run duration, logs and planned load before deciding P2 acceptance. Firmware readback, channel capacity and the host recovery review remain separate requirements.
