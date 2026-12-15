"""Mill parameters used by the offline mock. Inches, in/s, in/s^2.

PLACEHOLDERS. These are not measured machine values. Travel, velocity and
acceleration must come from P1 qualification and the reviewed P4 profile;
the live and sim backends read limits from LinuxCNC, never from here.
"""

TRAVEL_IN = ((0.0, 15.5), (0.0, 11.5), (-3.0, 0.0))   # X, Y, Z machine limits
HOME_IN = (0.0, 0.0, 0.0)
WORK_PROBE_TOOL = 99           # offline mock: the work probe is T99 (SIM INI [PROBE])
SETTER_XY = (14.5, 10.5)       # offline mock tool setter, as the SIM INI [PROBE]
SETTER_ZERO_Z = -3.5
SETTER_SEARCH_IN = 2.6
SETTER_REF_TOOL = 98           # setter calibration reference (R18), as the SIM INI
SETTER_REF_LENGTH = 3.0
POWER_UP_POSITION_IN = (7.0, 5.0, -1.0)               # unhomed start (mock)

MAX_VELOCITY_IN_S = (0.65, 0.65, 0.40)
MAX_ACCEL_IN_S2 = (15.0, 15.0, 10.0)
RAPID_VELOCITY_IN_S = MAX_VELOCITY_IN_S

SPINDLE_MIN_RPM = 6000
SPINDLE_MAX_RPM = 24000

# Override ranges (SIMULATED until ergonomic and spindle tests).
# Feed and spindle pot ranges live in machine/panel_decode.py (two segments,
# 100 % at the center detent, Codex panel contract B).
RAPID_SELECT_CODES = {1: 0.05, 2: 0.25, 3: 0.50, 4: 1.00}   # P05 code -> fraction

HOMING_TIME_S = 1.0
