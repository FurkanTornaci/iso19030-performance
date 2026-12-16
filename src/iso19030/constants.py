"""Numerical constants and limits taken from ISO 19030-2:2016.

Each value names the clause it comes from, so a change to the standard can be
traced to one place.
"""

from __future__ import annotations

KNOT = 1852.0 / 3600.0          # m/s per knot
G = 9.80665                     # gravitational acceleration, m/s2 (6.3.2)
R_AIR = 287.058                 # specific gas constant of dry air, J/(kg K) (Annex G, G.5)

DEFAULT_AIR_TEMPERATURE_C = 15.0      # Table 1, used when no air temperature is available
DEFAULT_AIR_PRESSURE_PA = 101_325.0   # Table 1, used when no air pressure is available
DEFAULT_PROPULSIVE_EFFICIENCY = 0.7   # Annex G, when eta_D0 and eta_DM are not known
DEFAULT_WIND_REFERENCE_HEIGHT_M = 10.0  # Annex E, when the wind-tunnel reference height is not known
WIND_PROFILE_EXPONENT = 1.0 / 7.0     # Annex E, Formula (E.3)

BLOCK_LENGTH = "10min"                # 5.4.5, consecutive non-overlapping blocks
MAX_SAMPLING_INTERVAL_S = 15.0        # 5.2, Table 2
CHAUVENET_LIMIT = 0.5                 # Annex I, Formula (I.7)

# Annex J a): limits on the standard error of the mean within a 10-min block.
STEADY_STATE_LIMITS = {
    "shaft_rpm": 3.0,                 # min-1
    "speed_through_water": 0.5,       # kn
    "speed_over_ground": 0.5,         # kn
    "rudder_angle": 1.0,              # deg
}
# Annex J b): twin-screw balance between shafts, as fractions.
TWIN_SCREW_POWER_LIMIT = 0.05
TWIN_SCREW_RPM_LIMIT = 0.01

# 6.3.2 reference conditions.
MIN_WATER_TEMPERATURE_C = 2.0
MAX_TRUE_WIND_SPEED_MS = 7.9          # Beaufort 0 to 4
MAX_RUDDER_ANGLE_DEG = 5.0
DISPLACEMENT_TOLERANCE = 0.05         # 4.5 and 6.3.2, fraction of the curve displacement
TRIM_TOLERANCE_LPP = 0.002            # 4.5, fraction of LPP

# 6.3.3 minimum period lengths, in days.
DRY_DOCKING_PERIOD_DAYS = 365
IN_SERVICE_MIN_DAYS = 365
MAINTENANCE_MIN_DAYS = 90             # trigger and effect: 3 months
FILTERED_SHARE_WARNING = 0.75         # 6.3.3.4, uncertainty is a lower bound above this share

# 7.2, Table 4: expected accuracy of each indicator, percentage points at 95 %.
EXPECTED_ACCURACY_PP = {
    "dry_docking_performance": 0.3,
    "in_service_performance": 0.3,
    "maintenance_trigger": 0.5,
    "maintenance_effect": 0.5,
}
