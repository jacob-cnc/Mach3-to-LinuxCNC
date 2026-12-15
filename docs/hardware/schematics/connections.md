# E07 | Connection schedule

Revision E. Review only. Each row is a proposed path. HOLD rows reserve interfaces only. Repeated rail names identify distribution nodes. Contact paths use suffix a before and b after the contact. Pin numbers on field devices require inspection.

## E01 / Incoming power  /  survey boundaries

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| AC1 | Incoming supply | Identify source and protection | Main isolator | HOLD |
| AC2 | Isolated distribution | Branch protection and stop review | Existing drive supply | HOLD |
| AC3 | Isolated distribution | Input rating and isolation | VFD line input | HOLD |
| AC4 | Isolated distribution | Confirm input and branch rating | PS1  logic   E02 | HOLD |
| AC5 | Isolated distribution | Confirm input and branch rating | PS2  field   E02 | HOLD |
| AC6 | Pump supply unknown | Existing manual switch / no Mesa control | Spindle cooling | HOLD |
| AC7 | Pump supply unknown | Manual switch / no Mesa control | Tool coolant | HOLD |
| PE1 | Incoming protective earth | Inspect bond network | Cabinet, door and machine | HOLD |
| PE2 | Protective earth network | Identify equipment PE points | Drive, VFD and spindle | HOLD |

## E02 / DC distribution and reference domains

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| L01 | PS1  +5 V | F1  /  logic branch | A1  P3.1   +5 V | Proposed |
| L02 | PS1  0 V logic | 0L  /  logic return | A1  P3.2   GND | Proposed |
| L03 | PS1  +5 V | F2  /  converter branch | A2  TB1.6   +5 V | Proposed |
| L04 | PS1  0 V logic | 0L  /  converter return | A2  TB1.1   GND | Proposed |
| L05 | PS1  +5 V | F3  /  wheel branch | X5  +5W   to E06D | HOLD |
| L06 | PS1  0 V logic | Wheel return | X5  0W   to E06D | Proposed |
| F01 | PS2  +24 V | F4  /  field contact branch | X24A/B  +24F | Proposed |
| F02 | PS2  0 V field | Field return only | X24A/B  0F | Proposed |
| L07 | A1  TB4.18 | Via E06C only | A3  J1.7 and J1.8 | HOLD |

## E03 / Existing stop circuit and status contacts

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| ST1 | Existing hardware stop | Trace actual interruption | Axis power / inhibit | HOLD |
| ST2 | Existing hardware stop | Trace actual interruption | VFD run / energy removal | HOLD |
| ST3 | Existing reset path | Check restart prevention | Machine permissive | HOLD |
| I09 | +24F | Healthy auxiliary  /  status only NO | A1  TB6.14   IN9 | Proposed |
| C09 | 0F | Shared with Z home E06A | A1  TB6.15   COM8/9 | Proposed |
| I17 | +24F | Optional ready contact NO | A1  TB5.2   IN17 | Proposed |
| I16 | +24F | E04 drive fault interface | A1  TB5.1   IN16 | HOLD |
| C17 | 0F | Shared field common | A1  TB5.3   COM16/17 | Proposed |

## E04 / Axis drives  /  common-positive candidate

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| M01 | A1  TB3.2   STEP0- | X   /   step | D1   PUL- | Proposed |
| M02 | A1  TB3.4   DIR0- | X   /   direction | D1   DIR- | Proposed |
| VX | A1  TB3.6   5VP | X   /   protected +5 V | D1   +5 common | Proposed |
| O01 | A1  TB5.15(-) / 16(+) | Optional enable interface | D1   ENA pair | HOLD |
| M03 | A1  TB3.8   STEP1- | Y   /   step | D2   PUL- | Proposed |
| M04 | A1  TB3.10   DIR1- | Y   /   direction | D2   DIR- | Proposed |
| VY | A1  TB3.12   5VP | Y   /   protected +5 V | D2   +5 common | Proposed |
| O02 | A1  TB5.17(-) / 18(+) | Optional enable interface | D2   ENA pair | HOLD |
| M05 | A1  TB3.14   STEP2- | Z   /   step | D3   PUL- | Proposed |
| M06 | A1  TB3.16   DIR2- | Z   /   direction | D3   DIR- | Proposed |
| VZ | A1  TB3.18   5VP | Z   /   protected +5 V | D3   +5 common | Proposed |
| O03 | A1  TB5.19(-) / 20(+) | Optional enable interface | D3   ENA pair | HOLD |

## E05A / Spindle  /  PWM and isolated speed reference

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| S01 | A1  TB4.9   PWM0+ | Active high | A2  TB1.3   PWM | Proposed |
| S02 | A1  TB4.11   DIR+ | High = CW at converter | A2  TB1.5   DIR | Proposed |
| S03 | A1  TB4.7   GND | Logic reference  /  review return path | A2  TB1.2   GND | Proposed |
| O00a | A2  TB1.4   ENABLE | Low enables converter | A1  TB5.14   OUT0+ | Proposed |
| O00b | A1  TB5.13   OUT0- | Switched return to logic domain | 0L   E02 | Proposed |
| A01 | A2  TB2.1   SP- | Analog low | VFD  GND | Proposed |
| A02 | A2  TB2.2   SPV | Speed demand | VFD  AI1 | Proposed |
| A03 | A2  TB2.3   SP+ | Reference supplied by VFD | VFD  10V | Proposed |

## E05B / Spindle  /  run boundary and cooling

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| R01 | A2  TB2.5(-) / 6(+)   ENA | Isolated sensing stage | K1   interface input | HOLD |
| R02 | K1   isolated NO contact | Verify X1 mode and COM | VFD   X1 / COM | HOLD |
| R03 | A2  TB2.7(-) / 8(+)   CW | Unallocated | No connection | HOLD |
| R04 | A2  TB2.9(-) / 10(+)   CCW | Unallocated | No connection | HOLD |
| I14 | +24F | Prove isolated fault contact | A1  TB6.22   IN14 | HOLD |
| I15 | Unassigned | Spare / no spindle cooling I/O | A1  TB6.23   IN15 | HOLD |
| C15 | 0F | Shared return | A1  TB6.24   COM14/15 | Proposed |
| O04 | A1  TB5.21(-) / 22(+) | Spare / no spindle cooling I/O | Unassigned | HOLD |
| O05 | A1  TB5.23(-) / 24(+) | Spare / no machining coolant I/O | Unassigned | HOLD |

## E06A / Travel limits and optional homes

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| I00 | +24F | X minimum NC | A1  TB6.1   IN0 | Proposed |
| I01 | +24F | X maximum NC | A1  TB6.2   IN1 | Proposed |
| C01 | 0F | Pair return | A1  TB6.3   COM0/1 | Proposed |
| I02 | +24F | Y minimum NC | A1  TB6.4   IN2 | Proposed |
| I03 | +24F | Y maximum NC | A1  TB6.5   IN3 | Proposed |
| C03 | 0F | Pair return | A1  TB6.6   COM2/3 | Proposed |
| I04 | +24F | Z minimum NC | A1  TB6.7   IN4 | Proposed |
| I05 | +24F | Z maximum NC | A1  TB6.8   IN5 | Proposed |
| C05 | 0F | Pair return | A1  TB6.9   COM4/5 | Proposed |
| I06 | +24F | X home (optional) NC | A1  TB6.10   IN6 | Proposed |
| I07 | +24F | Y home (optional) NC | A1  TB6.11   IN7 | Proposed |
| C07 | 0F | Pair return | A1  TB6.12   COM6/7 | Proposed |

## E06B / Cycle controls and measurement inputs

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| I08 | +24F | Z home (optional) NC | A1  TB6.13   IN8 | Proposed |
| I10 | +24F | SB1   C-NO   Cycle Start NO | A1  TB6.16   IN10 | Proposed |
| SB1L | SB1 LED+ red | Ring current and indication TBD | SB1 LED- black | HOLD |
| I11 | +24F | SB2   C-NO   Cycle Pause NO | A1  TB6.17   IN11 | Proposed |
| SB2L | SB2 LED+ red | Ring current and indication TBD | SB2 LED- black | HOLD |
| C11 | 0F | Pair return | A1  TB6.18   COM10/11 | Proposed |
| I12 | Work probe | Isolated sensing adapter | A1  TB6.19   IN12 | HOLD |
| I13 | Tool setter | Isolated sensing adapter | A1  TB6.20   IN13 | HOLD |
| C13 | Matched sensor return | Verify both sensor types | A1  TB6.21   COM12/13 | HOLD |

## E06C / Smart Serial  /  panel cable C1

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| C1.1 | A1  TB4.17   TX0- | Pair 1   /   Controller to panel | A3  J1.1   RX- | Proposed |
| C1.2 | A1  TB4.16   TX0+ | Pair 1   /   Controller to panel | A3  J1.2   RX+ | Proposed |
| C1.3 | A1  TB4.15   RX0- | Pair 2   /   Panel to controller | A3  J1.3   TX- | Proposed |
| C1.6 | A1  TB4.14   RX0+ | Pair 2   /   Panel to controller | A3  J1.6   TX+ | Proposed |
| C1.4 | A1  TB4.13   GND | Pair 3   /   Return branch A | A3  J1.4   GND | Proposed |
| C1.5 | A1  TB4.13   GND | Pair 3   /   Return branch B | A3  J1.5   GND | Proposed |
| C1.7 | A1  TB4.18   5VP | Pair 4   /   Power branch A | A3  J1.7   +5 V | HOLD |
| C1.8 | A1  TB4.18   5VP | Pair 4   /   Power branch B | A3  J1.8   +5 V | HOLD |

## E06D / Three independent MPG handwheels

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| P00.1 | HW1   A | XT2.14 / C3 / X wheel   /   A | A3  P2.14   ENC0A | Proposed |
| P00.2 | HW1   B | XT2.15 / C3 / X wheel   /   B | A3  P2.15   ENC0B | Proposed |
| P00.3 | HW1   V+ | X wheel   /   V+ | X5   +5W | HOLD |
| P00.4 | HW1   0 V | X wheel   /   0 V | X5   0W | Proposed |
| P01.1 | HW2   A | XT2.16 / C3 / Y wheel   /   A | A3  P2.16   ENC1A | Proposed |
| P01.2 | HW2   B | XT2.17 / C3 / Y wheel   /   B | A3  P2.17   ENC1B | Proposed |
| P01.3 | HW2   V+ | Y wheel   /   V+ | X5   +5W | HOLD |
| P01.4 | HW2   0 V | Y wheel   /   0 V | X5   0W | Proposed |
| P02.1 | HW3   A | XT2.18 / C3 / Z wheel   /   A | A3  P2.18   ENC2A | Proposed |
| P02.2 | HW3   B | XT2.19 / C3 / Z wheel   /   B | A3  P2.19   ENC2B | Proposed |
| P02.3 | HW3   V+ | Z wheel   /   V+ | X5   +5W | HOLD |
| P02.4 | HW3   0 V | Z wheel   /   0 V | X5   0W | Proposed |

## E06E / Rapid and jog selectors  /  six positions

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| P05.0 | SW1   C | XT1.1 / C2 / Rapid   /   Common | A3  P1.1   GND | Proposed |
| P05.1 | SW1   1 | XT1.11 / C2 / Rapid   /   5% | A3  P1.11   IN16 | Proposed |
| P05.2 | SW1   2 | XT1.12 / C2 / Rapid   /   25% | A3  P1.12   IN17 | Proposed |
| P05.3 | SW1   3 | XT1.13 / C2 / Rapid   /   50% | A3  P1.13   IN18 | Proposed |
| P05.4 | SW1   4 | XT1.14 / C2 / Rapid   /   100% | A3  P1.14   IN19 | Proposed |
| P05.5 | SW1   5 | XT2.7 / C3 / Reserved / external pull-up TBD | A3  P2.7   IN4 | HOLD |
| P05.6 | SW1   6 | XT2.8 / C3 / Reserved / external pull-up TBD | A3  P2.8   IN5 | HOLD |
| P06.0 | SW2   C | XT1.2 / C2 / Jog   /   Common | A3  P1.2   GND | Proposed |
| P06.1 | SW2   1 | XT1.15 / C2 / Jog   /   1 | A3  P1.15   IN20 | Proposed |
| P06.2 | SW2   2 | XT1.16 / C2 / Jog   /   2 | A3  P1.16   IN21 | Proposed |
| P06.3 | SW2   3 | XT1.17 / C2 / Jog   /   3 | A3  P1.17   IN22 | Proposed |
| P06.4 | SW2   4 | XT1.18 / C2 / Jog   /   4 | A3  P1.18   IN23 | Proposed |
| P06.5 | SW2   5 | XT2.9 / C3 / Reserved / external pull-up TBD | A3  P2.9   IN6 | HOLD |
| P06.6 | SW2   6 | XT2.10 / C3 / Reserved / external pull-up TBD | A3  P2.10   IN7 | HOLD |

## E06F / Analog overrides  /  center detent

| Path | Endpoint A | Function or contact | Endpoint B | State |
|---|---|---|---|---|
| P03.1 | RV1   CCW | XT2.1 / C3 / Feed   /   low | A3  P2.1   GND | Proposed |
| P03.2 | RV1   Wiper | XT2.3 / C3 / Feed   /   demand | A3  P2.3   IN0 | Proposed |
| P03.3 | RV1   CW | XT2.11 / C3 / Feed   /   high | A3  P2.11   AVDD | Proposed |
| P04.1 | RV2   CCW | XT2.2 / C3 / Spindle   /   low | A3  P2.2   GND | Proposed |
| P04.2 | RV2   Wiper | XT2.4 / C3 / Spindle   /   demand | A3  P2.4   IN1 | Proposed |
| P04.3 | RV2   CW | XT2.12 / C3 / Spindle   /   high | A3  P2.12   AVDD | Proposed |
