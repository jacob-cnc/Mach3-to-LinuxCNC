# Panel selections for review F

Review F supersedes B. This proposal uses the owner's listing screenshots and links. Verify delivered parts before revising terminal numbers. No live settings or purchase release.

## E06E selectors

Prefer two [uxcell 1P6T switches](https://www.amazon.com/dp/B07JKQ7YPP) if low-current operation, non-shorting transitions and stop order check out. Retain throws 1–4 as drawn. Leave 5 and 6 functionally blank on each dial but sense them separately. Proposed additions follow the [7I73 manual](https://www.mesanet.com/pdf/parallel/7i73man.pdf). IN4–7 need external pull-ups. Confirm bias network and mode readback before release.

| Selector | Throw 5 | Throw 6 | Mock expectation |
| --- | --- | --- | --- |
| SW1 rapid | P2.7 IN4 | P2.8 IN5 | Show unassigned and block new cycle requests. Active-cycle response remains R7. |
| SW2 jog | P2.9 IN6 | P2.10 IN7 | Inhibit all wheels and discard counts. Rebase on valid selection. |

Test six individual states per switch plus no contact, overlapping contacts and recovery. Never default to maximum. Retain the four-stop option if switch qualification fails. Skip [CYT1100](https://www.amazon.com/dp/B07DM2YMT4) for absolute settings. Keep two linear center-detent pots for RV1–2.

## E06B and E06D

- [Gebildet pair](https://www.amazon.com/dp/B07ZV4PW5H), 19 mm momentary. Green Start and red Pause. Listing harness shows green common, yellow NO, white NC, red LED positive and black LED negative. Verify continuity and minimum load before replacing 13–14 labels. Leave rings disconnected pending current and indication decisions. O04 remains spare.
- Three [60 mm handwheels](https://www.amazon.com/dp/B07G9FVHM8), one per axis. Listing claims 5 V and 100 PPR. Require output type, A/B levels, supply current and counts per physical detent. Leave complementary outputs unassigned pending verification.

## E02 supply and distribution allowances

Retain HDR-30 alternatives. At 115 VAC and before derating, applying the project 20% reserve gives these planning limits.

| Candidate | Rated | Planning allowance |
| --- | --- | --- |
| [PS1](https://www.amazon.com/dp/B0779Q3NWD) [HDR-60-5](https://www.meanwell.com/Upload/PDF/HDR-60/HDR-60-SPEC.PDF) | 5 V 6.5 A | 5.20 A total, 4.50 A after preliminary board loads |
| [PS2](https://www.amazon.com/dp/B0CLGPNF4N) [HDR-150-24](https://www.meanwell.com/Upload/PDF/HDR-150/HDR-150-SPEC.pdf) | 24 V 5.31 A | 4.248 A total before loads |

The listed HDR-150 is an alternative only. [Review F power map](schematics/power.md) supersedes the earlier bus layout. Use HDR-60-24 as the PS2 terminal template. The ANMBEST-style block is a preference for low-voltage circuits pending ratings.
