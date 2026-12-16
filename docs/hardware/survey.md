# P0 recovery manifest and P1 survey

Use this as the single owner checklist. Keep originals, serial numbers, configuration exports and location metadata private. Commit only sanitized observations. A blank or unknown field is never a pass.

## P0 · Before disturbing the working installation

- [ ] Identify the profile actually launched, Mach3 build, controller plugin and version, native units, screen set, custom macros, brains, tool table, fixtures and any external dependencies. Save a dated full installation backup privately. Vendor XML examples cannot substitute.
- [ ] Capture the VFD parameter set, panel selections and motor data without changing them. Record unreadable or unavailable parameters individually.
- [ ] Preserve a known-good job, drawing, setup, workholding and tooling. Agree on tolerances, usable envelope and baseline measurements. Record existing faults and unavailable measurements.
- [ ] Make two independent copies. Compare file counts, sizes and SHA-256 digests. Test retrieval into an isolated folder without overwriting the live installation. Document the restore sequence and any dependencies that cannot be restored offline.
- [ ] Identify the rollback owner and acceptable downtime. Stop the conversion if the backup is incomplete or a displaced connection cannot be identified. Document the original connections before removal.

| Manifest group | Local evidence ID | Capture date | Copy A/B checksums match | Recovery check and reviewer |
| --- | --- | --- | --- | --- |
| PC image and active Mach3 installation | pending | — | — | — |
| VFD settings and nameplates | pending | — | — | — |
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
| F05 | [Partial VFD plate](photos/vfd/angled-rating-plate.jpeg) | Complete VFD plate, original spindle order or OEM specification if available. Owner confirms water-cooled spindle has no nameplate. Record existing motor settings without treating them as ratings, cooling devices, existing speed control, run source and jumper record | S01–S02, O00. Both pumps manual. No relay selection required |
| F06 | Conflicting OEM examples | Switch count, endpoint labels, normal contact states, E-stop chain, reset and fault feedback | I00–I17 |
| F07 | Purchased Mesa pair and allocated spare panel board | Board revisions, existing firmware identification if available, PC/NIC details and panel mounting envelope | P2 and P00–P06 |
| F08 | Fixed XYZ panel selected | Confirm wheel type, knob spacing, screen size, forward-only spindle policy and representative reference job | Panel prototype and acceptance |
| F09 | Two existing scales and one TOAUTO order, nominal 5 µm | Per axis record model, stroke, DE9 key and pins, output levels, current, jumper positions, signed count change over measured travel and shield termination | [E04B and joint feedback](linear-scales.md) |

For each axis record motor → connector → drive → switch bank → controller. Preserve original dimensions with units. For each field cable record both endpoints, core IDs and any shared common in the [register](io-register.md). Do not infer signal identity from wire color.
