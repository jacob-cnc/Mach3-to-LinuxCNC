"""Mill parameters used by the offline mock. Inches, in/s, in/s^2.

PLACEHOLDERS. These are not measured machine values. Travel, velocity and
acceleration must come from P1 qualification and the reviewed P4 profile;
the live and sim backends read limits from LinuxCNC, never from here.
"""

TRAVEL_IN = ((0.0, 15.5), (0.0, 11.5), (-3.0, 0.0))   # X, Y, Z machine limits
HOME_IN = (0.0, 0.0, 0.0)
POWER_UP_POSITION_IN = (7.0, 5.0, -1.0)               # unhomed start (mock)

MAX_VELOCITY_IN_S = (0.65, 0.65, 0.40)
MAX_ACCEL_IN_S2 = (15.0, 15.0, 10.0)
RAPID_VELOCITY_IN_S = MAX_VELOCITY_IN_S

SPINDLE_MIN_RPM = 6000
SPINDLE_MAX_RPM = 24000

# Override ranges (SIMULATED until ergonomic and spindle tests).
FEED_OVERRIDE_RANGE = (0.0, 1.5)        # P03 pot 0..1 -> 0..150 %
SPINDLE_OVERRIDE_RANGE = (0.5, 1.2)     # P04 pot 0..1 -> 50..120 %
RAPID_SELECT_CODES = {1: 0.05, 2: 0.25, 3: 0.50, 4: 1.00}   # P05 code -> fraction

HOMING_TIME_S = 1.0
