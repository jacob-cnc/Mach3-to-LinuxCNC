"""Mill G-code quick reference (LinuxCNC RS274NGC), with mill examples.

A curated subset for a 3-axis mill, written for this project. Lathe-only
codes (G7/G8 diameter mode, G33 threading, G76, G96 CSS) are deliberately
left out. Whether a code is accepted for production is decided by plan item
P4.7, not by this table. The "Mock" column is computed from the offline
simulator's supported set, so it cannot drift from the code.
"""

from __future__ import annotations

from machine.gcode_sim import SUPPORTED_G, SUPPORTED_M

# (code, category, description, example)
CODES: list[tuple[str, str, str, str]] = [
    ("G0", "Motion", "Rapid move", "G0 X1 Y1"),
    ("G1", "Motion", "Linear feed move", "G1 X2 Y1 F20"),
    ("G2", "Motion", "Clockwise arc (I J centre offsets or R)", "G2 X1 Y0 I0.5 J0"),
    ("G3", "Motion", "Counter-clockwise arc", "G3 X0 Y1 I0 J0.5"),
    ("G4", "Dwell", "Pause for P seconds", "G4 P0.5"),
    ("G10 L1", "Setup", "Set a tool table entry", "G10 L1 P3 Z1.75 R0.0625"),
    ("G10 L2", "Setup", "Set a work system origin (machine position)", "G10 L2 P1 X6 Y3"),
    ("G10 L20", "Setup", "Set a work system so the current point reads the value",
     "G10 L20 P0 Z0"),
    ("G17", "Plane", "XY plane (mill default)", "G17"),
    ("G18", "Plane", "XZ plane", "G18"),
    ("G19", "Plane", "YZ plane", "G19"),
    ("G20", "Units", "Inch programming units", "G20"),
    ("G21", "Units", "Millimetre programming units", "G21"),
    ("G28", "Return", "Go to the stored G28 position", "G91 G28 Z0"),
    ("G30", "Return", "Go to the stored G30 position", "G30"),
    ("G38.2", "Probing", "Probe toward the part, error if no contact", "G38.2 Z-0.5 F5"),
    ("G40", "Cutter comp", "Cutter compensation off", "G40"),
    ("G41", "Cutter comp", "Cutter compensation left of path", "G41 D3"),
    ("G42", "Cutter comp", "Cutter compensation right of path", "G42 D3"),
    ("G43", "Tool length", "Tool length offset on (current tool, or H)", "G43"),
    ("G49", "Tool length", "Tool length offset off", "G49"),
    ("G53", "Coordinates", "Move in machine coordinates, this line only", "G53 G0 Z0"),
    ("G54", "Coordinates", "Work system 1 (default)", "G54"),
    ("G55-G59.3", "Coordinates", "Work systems 2 to 9", "G55"),
    ("G61", "Path", "Exact path mode", "G61"),
    ("G64", "Path", "Blending with tolerance P", "G64 P0.001"),
    ("G73", "Canned cycle", "Chip-break peck drilling", "G73 Z-0.5 R0.1 Q0.05 F8"),
    ("G80", "Canned cycle", "Cancel canned cycle", "G80"),
    ("G81", "Canned cycle", "Drill", "G81 Z-0.25 R0.1 F8"),
    ("G82", "Canned cycle", "Drill with dwell", "G82 Z-0.25 R0.1 P0.5 F8"),
    ("G83", "Canned cycle", "Peck drill with full retract", "G83 Z-0.75 R0.1 Q0.1 F8"),
    ("G90", "Distance", "Absolute coordinates", "G90"),
    ("G91", "Distance", "Incremental coordinates", "G91"),
    ("G92", "Coordinates", "Shift all systems (prefer G10 L20)", "G92 X0"),
    ("G92.1", "Coordinates", "Cancel G92 and zero its parameters", "G92.1"),
    ("G94", "Feed", "Units per minute feed", "G94"),
    ("G98", "Canned cycle", "Retract to the initial Z", "G98"),
    ("G99", "Canned cycle", "Retract to the R plane", "G99"),
    ("M0", "Program", "Pause; Start resumes", "M0"),
    ("M1", "Program", "Optional pause", "M1"),
    ("M2", "Program", "Program end", "M2"),
    ("M3", "Spindle", "Spindle forward at S rpm", "S12000 M3"),
    ("M4", "Spindle", "Reverse unavailable on this mill", "Forward only"),
    ("M5", "Spindle", "Spindle stop", "M5"),
    ("M6", "Tool", "Manual tool change to T (prompt on screen)", "T3 M6 G43"),
    ("M7", "Coolant", "Mist request. Shown as a prompt only: pumps are manual", "M7"),
    ("M8", "Coolant", "Flood request. Shown as a prompt only: pumps are manual", "M8"),
    ("M9", "Coolant", "Clears the coolant request", "M9"),
    ("M30", "Program", "Program end and rewind", "M30"),
]

LATHE_ONLY = ("G7", "G8", "G33", "G76", "G96")


def mock_simulates(code: str) -> bool:
    """True when the offline mock moves or acts on this code."""
    head = code.split()[0].split("-")[0]
    letter, num = head[0], head[1:]
    try:
        value = float(num)
    except ValueError:
        return False
    if letter == "G":
        return value.is_integer() and int(value) in SUPPORTED_G
    if letter == "M":
        return value.is_integer() and int(value) in SUPPORTED_M and value != 4
    return False
