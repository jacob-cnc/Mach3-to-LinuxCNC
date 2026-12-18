# Mach3 cabinet close-ups

[Hardware photo archive](../README.md) / [Conversion survey](../../survey.md)

These 18 original JPEGs show the cabinet before conversion. Wire colors describe the photographed end only. The photos do not establish continuity, live voltages or software assignments.

## Drive settings

Photos 01-03 show the FOYO FYDM504T case and charts. The sticker appears to end in DM504T-YHY. The printed supply ranges are 24-50 V DC and 20-40 V AC. The actual supply remains untraced.

Photos 04-06 show handwritten axis letters on removable plugs. These provisional readings use the numbered edge as ON, reading SW1 through SW8 in order. Confirm the ON marking and trace each motor before relying on the letters.

| Photo and mark | SW1 / 2 / 3 | Chart current | SW4 | SW5 / 6 / 7 / 8 |
| --- | --- | --- | --- | --- |
| 04 X | ON OFF ON | 3.5 A | OFF | OFF OFF ON ON |
| 05 Y | ON OFF ON | 3.5 A | OFF | OFF OFF ON ON |
| 06 Z | OFF OFF ON | 3.0 A | OFF | OFF OFF ON ON |

Jacob confirmed that Y SW3 is up, matching Y switches 1, 7 and 8. With up interpreted as ON, the Y bank matches X. The chart associates SW4 OFF with half current and the common SW5-8 pattern with 1,600 pulses/revolution. Peak versus RMS remains unresolved. Axis scale also requires screw lead and transmission ratio.

The six power positions appear to read V- black, V+ red, A+ red, A- blue, B+ green and B- black. The signal plug appears to carry red/blue on PUL+/PUL- and green/black on DIR+/DIR-. The enable pair looks empty.

## Controller and panel

Photos 07-08 and 14-15 show X, Y and Z populated and A apparently empty. Black appears at D-, blue at P- and red and green together at +5 V. This suggests a shared positive for pulse and direction. Verify both ends before reusing the harness with separate Mesa signal pairs. The board bears WWW.CDXHCTECH.COM and a Spartan-6 device. Input functions remain unverified.

Photo 16 shows a TB38 contact block with red and black leads. The image cannot establish contact state, panel function or participation in an emergency stop circuit.

## Supply and filter

Photos 10-12 show an MS-120-24 rated 100-120 V AC at 2.4 A or 200-240 V AC at 1.2 A, 50/60 Hz. Output is 24 V DC at 5 A (120 W). L and N appear to carry paired red and black wires respectively. Yellow/green is at earth. Two COM and two +V terminals follow. Trace the loads before assigning this supply to AC2.

Photo 09 shows a CW1B-10A-L filter marked 115/250 V, 10 A, 50/60 Hz. If it feeds the VFD, its 10 A marking is below the drive's 20 A input rating. Trace LINE and LOAD and resolve the ratings before accepting that path. Proximity alone cannot establish a series connection.

## Spindle drive

Photo 13 identifies a Nantong Huijun MK100-1S2.2G-DK, 2.2 kW. The plate lists single-phase 100-110 V AC, 20 A, 50/60 Hz input and three-phase 0-110 V AC, 20 A, 0-600 Hz output. A nominal 120 V feed exceeds the printed input range. Verify permitted tolerance. The [spindle record](../../../spindle-review.md) lists 400 Hz. The drive label warns to wait 10 minutes after power down before cover removal.

| Photos | Visible connections |
| --- | --- |
| 09 | Two yellow/green earth leads, R/L brown, T/N blue, U red, V black and W green/teal. S, +DC and PB appear empty. Verify the green W conductor independently of earth. |
| 17-18 | GND black, AI1 green, AI2 empty, 10V red and X1 blue. X2 and X3 appear empty. |
| 09, 17 | COM appears black. A metal link spans SEL and 24V. Keep COM and GND distinct in the record. |

The wiring suggests an analog reference and a discrete command. Confirm the frequency source, X1 assignment, input logic and command source against the saved VFD parameters.

## Photo index

| Photo | Detail | Original filename |
| --- | --- | --- |
| [01](01-drive-chart.jpg) | FOYO FYDM504T case, current chart and signal plug | 1-Photo-1.jpg |
| [02](02-drive-power.jpg) | Drive supply range and motor plug | 2-Photo-2.jpg |
| [03](03-motor-terminals.jpg) | Motor phases and pulse table | 3-Photo-3.jpg |
| [04](04-x-switches.jpg) | X mark, switches and 24 V DC fan | 4-Photo-4.jpg |
| [05](05-y-switches.jpg) | Y mark and switch bank (SW3 confirmed up by owner) | 5-Photo-5.jpg |
| [06](06-z-switches.jpg) | Z mark and switches | 6-Photo-6.jpg |
| [07](07-axis-outputs.jpg) | Axis output legends | 7-Photo-7.jpg |
| [08](08-axis-wires.jpg) | Axis conductor grouping | 8-Photo-8.jpg |
| [09](09-vfd-filter.jpg) | VFD terminals and adjacent line filter | 9-Photo-9.jpg |
| [10](10-supply-plate.jpg) | MWKJ MS-120-24 ratings | 10-Photo-10.jpg |
| [11](11-supply-wiring.jpg) | AC and DC wire groups | 11-Photo-11.jpg |
| [12](12-supply-terminals.jpg) | Supply terminal legends and adjustment | 12-Photo-12.jpg |
| [13](13-vfd-plate.jpg) | Unobstructed MK100 rating plate | 13-Photo-13.jpg |
| [14](14-controller-io.jpg) | Controller terminal overview | 14-Photo-14.jpg |
| [15](15-controller-board.jpg) | PCB markings and axis connectors | 15-Photo-15.jpg |
| [16](16-panel-contact.jpg) | Rear panel contact block and leads | 16-Photo-16.jpg |
| [17](17-digital-inputs.jpg) | X inputs and SEL jumper | 17-Photo-17.jpg |
| [18](18-analog-inputs.jpg) | Analog terminals and X1 | 18-Photo-18.jpg |
