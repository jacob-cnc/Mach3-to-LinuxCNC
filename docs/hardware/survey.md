# P0 recovery manifest and P1 survey

Use this as the single owner checklist. Keep originals, serial numbers, configuration exports and location metadata private. Commit only sanitized observations. A blank or unknown field is never a pass.

## P0 · Before disturbing the mill

- [ ] Preserve available mill-specific controller records and dependencies privately. Jacob confirmed the local Mach3 installation never commissioned the mill. Exclude that installation and vendor defaults from the as-built record.
- [ ] Capture the VFD parameter set, panel selections and motor data without changing them. Record unreadable or unavailable parameters individually.
- [ ] Preserve an existing job if available or define a reference job. Record its drawing, setup, tooling, workholding, tolerances and usable envelope. Document existing faults and unavailable measurements.
- [ ] Make two independent copies. Compare file counts, sizes and SHA-256 digests. Test retrieval into an isolated folder without overwriting the live installation. Document the restore sequence and any dependencies that cannot be restored offline.
- [ ] Identify the rollback owner and acceptable downtime. Stop the conversion if the backup is incomplete or a displaced connection cannot be identified. Document the original connections before removal.

| Manifest group | Local evidence ID | Capture date | Copy A/B checksums match | Recovery check and reviewer |
| --- | --- | --- | --- | --- |
| Mill-specific controller records, if any | pending | — | — | — |
| VFD settings and nameplates | labels recorded, settings pending | — | — | — |
| Reference program and inspection results | pending | — | — | — |
| Wiring photographs and rollback map | [Partial photo set](photos/README.md) | — | — | — |

## P1 · One cabinet survey

With hazardous energy isolated and absence of voltage verified by a qualified person, capture the following. Leave covers and conductors undisturbed where possible. No live measurements are requested here.

| ID | Existing evidence | Missing record | Affects |
| --- | --- | --- | --- |
| F01 | Close-ups only | Owner handles mechanical layout. Record only electrical cable endpoints, supply locations and bonding interfaces | E00, E07 |
| F02 | [AC2 drive supply comparison](bom-loads.md#xyz-drive-supply--ac2-survey) only. Installed label missing | All supply plates, input protection, disconnect, protective earth and rail destinations | E01, E02 |
| F03 | [Drivers](photos/steppers/driver-labels.jpeg) and [switches](photos/steppers/driver-dip-switches.jpeg) | Deferred to owner. Label X/Y/Z by traced endpoint, record each switch bank with ON marker, exact suffix and enable wiring | M01–M06, O01–O03 |
| F04 | [One motor](photos/steppers/fy56el300b-8p-nameplate.png) | Remaining plates, screw lead, drive ratio, travel, Z restraint and motor-to-axis identity | P4 scale and P6 |
| F05 | [Drive and spindle identified](../spindle-review.md#installed-hardware). MK100-1S2.2G-DK and water-cooled GDZ-80-2.2B, 110 V, 400 Hz | Retain parameter backup. Verify supply compatibility, output ratings, motor current, direction limits, cooling, speed and run sources, jumper and fault assignments | S01–S02, O00. Both pumps manual. |
| F06 | One switch per axis at X+, Y+, Z+, shared with home | Confirm wiring identities, polarity, contact states, overtravel protection, E-stop chain, reset and fault feedback | I01, I03, I05. Minimum and separate home switches absent |
| F07 | Purchased Mesa pair and allocated spare panel board | Board revisions, existing firmware identification if available, PC/NIC details and panel mounting envelope | P2 and P00–P06 |
| F08 | Fixed XYZ panel selected | Confirm wheel type, knob spacing, screen size, forward-only spindle policy and representative reference job | Panel prototype and acceptance |
| F09 | Two existing scales and one TOAUTO order, nominal 5 µm | Per axis record model, [mounted endpoints and allowances](linear-scales.md#f09-scale-fit-before-wiring), stroke, DE9 key and pins, output levels, current, jumper positions, signed count change over measured travel and shield termination | [E04B and joint feedback](linear-scales.md) |

For each axis record motor → connector → drive → switch bank → controller. Preserve original dimensions with units. For each field cable record both endpoints, core IDs and any shared common in the [register](io-register.md). Do not infer signal identity from wire color.
