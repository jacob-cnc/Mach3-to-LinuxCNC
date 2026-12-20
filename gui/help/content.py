"""Operator help topics for the mill GUI (HTML for QTextBrowser).

Describes what THIS software does. Hardware facts (wiring, drive settings,
limits) belong to Codex's documents and are not restated here; values the
GUI shows as placeholders are called placeholders.
"""

from __future__ import annotations

TOPICS: list[tuple[str, str, str]] = [
    # (category, title, html)
    ("Getting started", "Modes and the banner", """
<h2>Modes and the banner</h2>
<p>The GUI always starts in one explicit mode, shown in the coloured banner at the top.
There is no automatic fallback between modes.</p>
<table border="1" cellpadding="6" cellspacing="0">
<tr><th>Banner</th><th>Mode</th><th>What moves</th></tr>
<tr><td>OFFLINE MOCK (purple)</td><td>offline</td><td>Nothing. A simulated machine and
simulated panel inside the GUI.</td></tr>
<tr><td>LINUXCNC SIMULATION (blue)</td><td>sim</td><td>Nothing physical. LinuxCNC runs the
<code>config/sim</code> profile with motion looped back in software.</td></tr>
<tr><td>LIVE (red)</td><td>live</td><td>The machine. Not released until the
commissioning gates are closed.</td></tr>
</table>
<p>SIM and LIVE attach only to a LinuxCNC whose INI declares the same profile
(<code>[MILL_GUI] PROFILE</code>). A failed attach leaves the window open with every
command locked and the reason in the status line.</p>
"""),
    ("Getting started", "Cold start", """
<h2>Cold start</h2>
<p>Use this sequence for rehearsal. LIVE remains unreleased.</p>
<ol>
<li>Check the mode banner and resolve the cause of any stop. Restoring the
E-stop contact alone must leave the controller in <b>E-STOP</b>.</li>
<li>Press <b>Reset</b> once. Verify that power stays <b>OFF</b>. If reset is
refused, check Diagnostics for the cause before proceeding.</li>
<li>Use <b>Machine On</b> separately when ready to enable the axes.</li>
<li>Press <b>Home All</b> on the Manual tab. The homing order comes from the machine's INI
(the SIM profile homes Z first, then X and Y). Offline Home All simulates only the
final position at the positive travel limits. Move toward smaller coordinates to
leave room for the job before setting work zero.</li>
<li>Check the DRO in Machine view, then switch back to Work view.</li>
</ol>
<p>Jogging, MDI and programs are refused until every axis is homed. The refusal reason
appears in the status line in the tab row.</p>
"""),
    ("Getting started", "Keyboard", """
<h2>Keyboard</h2>
<p><b>Enter in the MDI field can command motion.</b> Check the literal command
and its units before pressing Enter. Changing display units does not rewrite MDI.</p>
<table>
<tr><td><b>Esc</b></td><td>Abort the program, MDI or jog. Works from any field.
It does not replace the E-stop.</td></tr>
<tr><td><b>Ctrl+1 … Ctrl+8</b></td><td>Select a tab, left to right.</td></tr>
<tr><td><b>F1</b></td><td>Open Help.</td></tr>
<tr><td><b>F12</b></td><td>Inspect: show or hide short element codes such as M12, to say exactly which panel or button a layout note is about.</td></tr>
<tr><td><b>Shift+F12</b></td><td>Inspect legend: a window listing what each code on this tab is.</td></tr>
<tr><td><b>Ctrl+O / Ctrl+S / Ctrl+F</b></td><td>Edit tab: open, save, find.</td></tr>
<tr><td><b>Enter</b></td><td>MDI: send the typed command (MDI field only).</td></tr>
</table>
<p>Keyboard jogging is unavailable. Wheel jogging requires a fitted or simulated panel. Buttons never take keyboard focus, so
Space and Enter cannot press one by accident; use the touchscreen or mouse.</p>
"""),
    ("Panel", "7I73 not fitted", """
<h2>7I73 not fitted</h2>
<p>The initial LIVE draft has no handwheels or override knobs. Feed and spindle
overrides are fixed at 100% and rapid at 25%. The cabinet Start and Pause buttons
are separate. The wheel and knob topics apply only to a fitted or simulated panel.</p>
<p>If a limit is active or overridden, stop and request recovery review. This
profile has no wheel, screen or keyboard jog for backing off a switch.</p>
"""),
    ("Panel", "Handwheels and the knob", """
<h2>Handwheels and the knob</h2>
<p>Each axis has its own handwheel (P00 X, P01 Y, P02 Z). The shared knob (P06) selects
the scale. The Manual tab shows the travel per count for the current knob position and
jog mode.</p>
<ul>
<li><b>Incremental</b>: each count moves a fixed distance.</li>
<li><b>Velocity</b>: turning speed sets jog speed.</li>
<li>A change between Incremental and Velocity waits until all axes are at rest.</li>
<li>The wheels work only when the machine is on, homed, in manual mode, with no program
active, no tool change waiting and the knob on positions 1-4. Positions 5 and 6 are
blank: they lock the wheels. Counts turned while the wheels are locked are discarded,
never replayed.</li>
</ul>
<p>Knob scales are placeholders until the panel is qualified.</p>
"""),
    ("Panel", "Overrides", """
<h2>Overrides</h2>
<p>Feed (P03) and spindle (P04) overrides are potentiometers with 100 % at the centre
detent. The Manual tab shows the requested and the applied value. Rapid select (P05) uses
positions 1-4. Between positions, and on the blank positions 5 and 6, the last valid value
is held and a new Start is refused until the switch is back on 1-4.</p>
<p>Ranges are placeholders until the ergonomic and spindle tests.</p>
"""),
    ("Panel", "Cycle Start and Pause", """
<h2>Cycle Start and Pause</h2>
<p>Start (I10) and Pause (I11) are the panel buttons. They count only after a clean
release, so a button held during power-up does nothing.</p>
<table border="1" cellpadding="6" cellspacing="0">
<tr><th>State</th><th>Start</th><th>Pause</th></tr>
<tr><td>Idle</td><td>Asks the GUI to validate the loaded program, then runs it from line
one</td><td>Nothing</td></tr>
<tr><td>Running</td><td>Nothing</td><td>Feed hold</td></tr>
<tr><td>Paused</td><td>Resumes</td><td>Nothing (never toggles)</td></tr>
<tr><td>Single block, paused</td><td>Runs the next line</td><td>Nothing</td></tr>
</table>
<p><b>OFFLINE MOCK only</b> includes a <b>Simulated panel (offline)</b> on
the Manual tab. Scroll within that panel to find <b>Cycle Start</b> and
<b>Cycle Pause</b>. Press and release each button to simulate its panel input.</p>
<p>LinuxCNC SIM and LIVE have no on-screen Start. Abort and Single Block
are on the Manual and Run tabs.</p>
"""),
    ("Setup", "Work zero and offsets", """
<h2>Work zero and offsets</h2>
<p><b>Touch-off</b> (Manual tab) sets the active work system so that the current tool
position reads the value you enter (G10 L20). Use it with the tool that will cut.</p>
<p>The <b>Offsets</b> tab shows G54 to G59.3, G92 and the active tool length. Values
there are the machine position of each work zero (G10 L2). <b>Make active</b> selects a
system. A G92 shift adds to every system: the tab warns while one is active and
<b>Clear G92</b> removes it.</p>
<p>In SIM and LIVE the active system is read live from LinuxCNC. The others come from the
parameter file and each row says which source it shows.</p>
"""),
    ("Setup", "Tools and tool changes", """
<h2>Tools and tool changes</h2>
<p>The <b>Tools</b> tab shows the controller's tool table: number, diameter, length
offset and comment. Edits are refused while a program is active.</p>
<p><b>Change to this tool</b> issues <code>M6 T&lt;n&gt; G43</code>. LinuxCNC stops the
spindle (unless the INI sets TOOL_CHANGE_WITH_SPINDLE_ON) and waits. An orange banner names the tool. Fit the tool, then press
<b>Tool is in: continue</b>. Confirm is refused while the spindle is commanded on.
<b>Cancel (abort)</b> abandons the change. While a change waits, jogging and MDI are
refused.</p>
<p>A program's own M6 raises the same banner. If you edit the length of the tool that is
already in the spindle, the new length applies at the next tool change or G43. The Tools
tab warns until then.</p>
"""),
    ("Setup", "Probing a surface or an edge", """
<h2>Probing a surface or an edge (SIM)</h2>
<p>The work probe (I12) finds the top of the part, or one X or Y edge, and proposes the
work offset on that axis. On the
machine this stays refused until the probe is qualified (PR1-PR5); touch-off on the
Manual tab never needs a probe.</p>
<ol>
<li>Load the work probe as its tool (T99 in SIM) with a tool change, so its length is
applied with G43.</li>
<li>For a surface, jog over the part within the search distance. For an edge, jog beside
the part with the tip below its top, and pick the direction toward the edge. Nothing may
touch either device.</li>
<li>On the <b>Probing</b> tab, pick the cycle, check the settings and what the touched
surface or edge should read (0 for a datum), then press <b>Probe</b>. LinuxCNC searches,
backs off, measures slowly and retracts. Esc aborts. An edge is the contact plus the tip
radius from the tool table diameter (not yet calibrated).</li>
<li>Check the <b>Result</b>: the measured contact is shown apart from the proposed work
offset and the change. Press <b>Apply</b> to write it to the active system.</li>
</ol>
<p><b>Bore centre</b>: start near the centre with the tip below the top of the bore. The
cycle probes both X walls, moves to the X centre, probes both Y walls and stops at the
centre. The X diameter is only exact if you started on the Y centre: run it twice when
the diameter matters. Apply sets both X and Y.</p>
<p><b>Boss centre and corner</b> (from outside): enter the probing Z and a clearance Z for
the probe tip in the active system, plus the highest point of stock, fixture or clamps
anywhere the probe travels. The clearance must be above that height; the entry is for this
session only and is wiped if the tool, its length, the active system or G92 changes. It
checks height only: side clearance and holder fit are still yours to check. For a boss enter its rough size and an approach margin; for a corner, which corner and how
far along each face to probe. The whole path is checked against travel first. Every move
across happens at the clearance; at each approach point the probe goes down guarded, and a
touch on the way down stops the cycle where it is. After each side it backs away and must
read released before it lifts. A fault never triggers a recovery move: jog clear yourself.</p>
<p>No contact within the search distance stops with a message and changes nothing. If
the tool, its length, the active system or G92 changes after measuring, Apply is refused:
probe again.</p>
<p>Only the device the cycle uses can stop its move: a work-probe cycle listens to the work
probe only, a tool measurement to the tool setter only. A touch on the other device during
the cycle aborts it at once and measures nothing, and so does a probe that still reads
contact after the retract. Check the device and its cable before trying again.</p>
<p><b>Calibrating the work probe</b> (bottom right). <i>Tip</i>: put the probe in a ring
gauge with its tip below the top, enter the ring's inside diameter and press Calibrate tip.
Three bore passes run; the first only centres, the other two measure. The effective tip
diameter is shown for X and Y of each pass with their spread; passes that disagree by more
than 0.0005 in cannot be applied. <i>Length</i>: over a plane whose Z in the active system
you know (for example one touched off with a cutter), enter that Z and press Calibrate
length. Both only propose a value: Apply to probe writes it to the probe's tool table entry
(and re-applies G43 for a length). An abort, a failed pass or any change of tool, length,
work system or G92 discards the calibration.</p>
"""),
    ("Running", "Running a program", """
<h2>Running a program</h2>
<ol>
<li>Open the file on the <b>Edit</b> tab and <b>Preview</b> it. The preview is a rough
guide, not the LinuxCNC interpreter.</li>
<li>Press <b>Check</b> (SIM or LIVE only). LinuxCNC's own interpreter reads the program
with the current tool table, work offsets and tool in the spindle. It shows the first
error with its line, or whether any move would go beyond the travel limits, and selects
that line. Edit, then Check again. Offline there is no interpreter, so Check is
unavailable.</li>
<li><b>Save</b>, then <b>Load to controller</b>.</li>
<li>Press Start on the panel. The GUI checks the run first (see Troubleshooting).
In SIM, a fresh Start also needs a passing <b>Check</b> of the program as loaded: the
Run tab shows whether it has one, and has its own Check button. Loading again, a
touch-off, a tool or offset change, an abort or the end of a run all need a new Check.
In LIVE only a <b>dry run</b> (air cut) may start: see Dry run below. Offline (mock)
Start is not checked.</li>
<li>Follow the run on the <b>Run</b> tab: the listing tracks the executing line and the
preview shows the tool.</li>
</ol>
<h3>Dry run (air cut)</h3>
<p>The Run tab's <b>Job setup and dry run</b> panel lists every tool and work system the
loaded program executes (comments and CAM tool lists never count). Each row is
<b>set</b> (touch-off, offset or tool entry made in this GUI and unchanged since),
<b>not recorded</b>, <b>changed</b> outside the GUI, or <b>missing</b> from the tool
table. Set the item, or select it and press <b>Confirm selected</b> to accept its
current value for this load. The CAM record column compares the program's CAM tool
notes with the tool table; it is advice only.</p>
<p><b>Arm dry run</b> raises Z of every work system the program uses by the lift and
holds the spindle off in HAL. A red band shows the lift for as long as it applies.
Press <b>Check</b>, then Start on the panel. The end of the run, Abort, E-stop or
<b>End dry run</b> restores the original offsets. If the GUI closed during a dry run,
it asks you to restore them before anything else.</p>
<p>Drag the divider between the editor and preview to resize them. The next session
remembers the split with at least 20% reserved for each pane. It starts in inches.
Open and check the intended program again.</p>
<p>The Run tab always shows the file the controller has loaded, not the editor text.
Editing after loading blocks the next Start until you save and load again.</p>
"""),
    ("Running", "Run from line", """
<h2>Run from line (resume)</h2>
<p>Use this to pick a program up partway through, for example after a broken tool.</p>
<ol>
<li>With the program loaded and the machine idle, click the line to resume at in the
<b>Run</b> tab listing (or type it in <b>Resume at line</b>).</li>
<li>Press <b>Run from line</b>. The GUI shows what it will do first: raise Z to the top of
travel, change tool if needed, apply tool length, set the work system, start the spindle,
move over the start point and feed down. Check it, then press <b>Arm resume</b>.</li>
<li>Press Start on the panel. The normal start checks still apply.</li>
</ol>
<p>The listing keeps the original line numbers. <b>Cancel resume</b> reloads the full
program. A resume runs once; load the program again for a full run.</p>
<p><b>Patterns.</b> A pattern posted as a subroutine (<code>o100 sub</code> ...
<code>o100 endsub</code>, then one <code>o100 call</code> per copy) restarts at a call
line: pick the call of the copy to start from. The GUI copies the subroutine to the top
of the restart file. Lines inside the subroutine cannot be picked.</p>
<p>The GUI refuses lines it cannot resume safely: inside subroutines, after G92/G52 or
G53 moves, in incremental mode, with cutter compensation or a canned cycle other than
G73/G81/G82/G83 active, with no tool selected or no feed set. Restart from an earlier
line instead.</p>
<p><b>Drilling cycles.</b> Inside a G73, G81, G82 or G83 cycle you can resume at any hole:
the GUI moves over the previous hole at the cycle's retract height, restores G98 or G99,
and writes the cycle's G code, Z, R, Q and P onto the first resumed hole line. The
listing shows the restored words on that line.</p>
"""),
    ("Running", "Coolant", """
<h2>Coolant</h2>
<p>Both coolant pumps, for machining and for the spindle, are switched <b>by hand</b>.
The controller does not run them and cannot tell whether they are on.</p>
<p>If a program contains <b>M8</b> (flood) or <b>M7</b> (mist), the Run tab says
"Program asks for ... : pumps are manual". That is a reminder to switch the pump yourself,
not a sign that it is running. <b>M9</b>, abort, E-stop, Machine Off and program end clear
the reminder.</p>
"""),
    ("Running", "Units", """
<h2>Units</h2>
<p>The machine is inch-native. The IN and MM buttons change only how numbers are shown and
entered, using exactly 25.4 mm per inch. They never send a command and never change the
interpreter's G20/G21, which the ribbon shows separately.</p>
<p>MDI text is sent literally, so it follows the interpreter's G20/G21. Programs must
declare G20 or G21 before their first move, or Start is refused.</p>
"""),
    ("Help", "Raw scale counts and Mesa link", """
<h2>Raw scale counts and Mesa link</h2>
<p>In the LIVE draft, Diagnostics shows signed X, Y and Z encoder counts.
They stay in counts when you switch between inches and millimetres. They are
neither work coordinates nor handwheel requests. OFFLINE and SIM do not report
physical scale readings.</p>
<p>In the LIVE HAL table, each axis has three inch readings. For X,
x-pos-cmd is the motor position request, x-pos-fb is scaled table feedback,
and x-pulse-estimate is the position estimated from generated steps.
The pulse estimate can have a different origin. Compare changes over the
same interval. These samples are for inspection and do not qualify the scale.
A dash means unavailable. The values stay in inches across display changes.</p>
<p>F09 start and end record the next available sample at each endpoint in Diagnostics.
A complete pair appears as an interval in Save log. Discard interrupted observations.
The controls require fresh counts and machine off or E-stop status. This display cannot
verify physical isolation. For the F09 survey, preserve the whole X, Y, Z row at both ends of each
recorded interval. Use independently measured travel. A missing value is
unknown. Never enter zero in its place.</p>
<p><b>Scale counts unavailable</b> means the readings cannot be used.
If <b>Mesa link fault latched</b> appears, stop and record the fault.
Discard interrupted intervals even if the connection returns.</p>
"""),
    ("Help", "Troubleshooting", """
<h2>Troubleshooting</h2>
<table border="1" cellpadding="6" cellspacing="0">
<tr><th>Message</th><th>Meaning</th></tr>
<tr><td>not connected / machine data stale</td><td>No fresh status from the controller.
Every command is locked until it returns.</td></tr>
<tr><td>I09 stale / I09 missing / I14 ...</td><td>A mandatory status input (E-stop chain,
VFD fault) is not reported valid and healthy. Motion is refused.</td></tr>
<tr><td>machine not homed</td><td>Home All first.</td></tr>
<tr><td>program active</td><td>Not allowed while a program runs, is paused or waits in
single block.</td></tr>
<tr><td>tool change to Tn waiting for the operator</td><td>Answer the orange banner.</td></tr>
<tr><td>Start refused: no program loaded</td><td>Load a file from the Edit tab.</td></tr>
<tr><td>Start refused: unsaved or unloaded edits</td><td>Save, then Load to controller.</td></tr>
<tr><td>Start refused: program does not declare G20/G21</td><td>Add G20 or G21 before the
first move.</td></tr>
<tr><td>spindle is commanded on</td><td>Stop the spindle before confirming a tool
change.</td></tr>
</table>
<p>Diagnostics shows command results and controller messages. Before closing the GUI,
choose Save log to write a new JSON file in Industry Mill Logs under your home folder.
The file includes local times, the mode at export and the number of missing rows.
Check it for private paths and commands before sharing. Logs are not restored on restart.</p>
"""),
]
