"""The ship data file: column names, units and what each column is for.

A ship's data file holds one row per sample (time step) and one column per
quantity, with the names and units below. It combines whatever sources the
ship has (data logger, noon reports, weather and depth data) into one table;
see templates/DATA_FORMAT.md. Every stage of the processing works on these names.
"""

from __future__ import annotations

from dataclasses import dataclass

TIMESTAMP = "timestamp"                       # UTC

# Primary parameters (ISO 19030-2, 4.2)
STW = "speed_through_water"                   # kn
POWER = "delivered_power"                     # kW
POWER_PORT = "delivered_power_port"           # kW, twin screw
POWER_STBD = "delivered_power_stbd"           # kW, twin screw

# Secondary parameters (ISO 19030-2, Table 1)
SOG = "speed_over_ground"                     # kn
HEADING = "heading"                           # deg, true
RPM = "shaft_rpm"                             # min-1
RPM_PORT = "shaft_rpm_port"
RPM_STBD = "shaft_rpm_stbd"
TORQUE = "shaft_torque"                       # kNm (Annex B)
TORQUE_PORT = "shaft_torque_port"
TORQUE_STBD = "shaft_torque_stbd"
RUDDER = "rudder_angle"                       # deg
REL_WIND_SPEED = "relative_wind_speed"        # m/s, at anemometer height
REL_WIND_DIR = "relative_wind_direction"      # deg, 0 = head wind, from the bow clockwise
TRUE_WIND_SPEED = "true_wind_speed"           # m/s, at anemometer height
TRUE_WIND_DIR = "true_wind_direction"         # deg, direction the wind comes from, true north
WATER_DEPTH = "water_depth"                   # m, positive
WATER_TEMP = "water_temperature"              # degC
AIR_TEMP = "air_temperature"                  # degC
AIR_PRESSURE = "air_pressure"                 # Pa inside the package; hPa in the data file (see io)
WAVE_HEIGHT = "wave_height"                   # m, significant height of wind waves and swell combined
SWELL_HEIGHT = "swell_wave_height"            # m, significant height of the swell part
DRAUGHT_FWD = "draught_fwd"                   # m, static draught forward
DRAUGHT_AFT = "draught_aft"                   # m, static draught aft
DISPLACEMENT = "displacement"                 # t
LOADING_CONDITION = "loading_condition"       # text: ballast or laden
LAT = "latitude"                              # deg
LON = "longitude"                             # deg
IN_ICE = "in_ice"                             # 0/1, optional flag for ice trading (6.3.2)

# Derived columns added by the processing
BLOCK = "block"
DRAUGHT_MEAN = "mean_draught"
TRIM = "trim"                                 # m, positive by the stern

ANGULAR = frozenset({HEADING, REL_WIND_DIR, TRUE_WIND_DIR})
TEXT = frozenset({TIMESTAMP, LOADING_CONDITION})

UNITS = {
    STW: "kn", SOG: "kn", POWER: "kW", POWER_PORT: "kW", POWER_STBD: "kW",
    HEADING: "deg", RPM: "1/min", RPM_PORT: "1/min", RPM_STBD: "1/min",
    TORQUE: "kNm", TORQUE_PORT: "kNm", TORQUE_STBD: "kNm", RUDDER: "deg",
    REL_WIND_SPEED: "m/s", REL_WIND_DIR: "deg", TRUE_WIND_SPEED: "m/s", TRUE_WIND_DIR: "deg",
    WATER_DEPTH: "m", WATER_TEMP: "degC", AIR_TEMP: "degC", AIR_PRESSURE: "Pa",
    WAVE_HEIGHT: "m", SWELL_HEIGHT: "m",
    DRAUGHT_FWD: "m", DRAUGHT_AFT: "m", DISPLACEMENT: "t", LAT: "deg", LON: "deg",
}

# How strongly a column is needed.
REQUIRED = "required"                 # the run stops without it
ONE_OF = "one of"                     # one of the alternatives must be given
RECOMMENDED = "recommended"           # without it a check is skipped or a default is used, as a noted deviation
OPTIONAL = "optional"                 # extra checks or labels


@dataclass(frozen=True)
class Column:
    """One column of the ship data file."""

    name: str
    unit: str
    need: str
    meaning: str
    used_for: str
    typical_source: str


# The template of the ship data file, in the order of templates/ship_data_template.csv.
DATA_COLUMNS: tuple[Column, ...] = (
    Column(TIMESTAMP, "UTC", REQUIRED, "Time of the sample, ISO 8601, e.g. 2024-03-01T12:00:00Z",
           "everything", "data logger"),
    Column(STW, "kn", REQUIRED, "Speed through water", "performance value (5.4.7)", "speed log"),
    Column(SOG, "kn", REQUIRED, "Speed over ground", "steady state (Annex J), true wind (Annex E)", "GPS"),
    Column(POWER, "kW", ONE_OF, "Delivered (shaft) power; or give shaft_torque instead",
           "performance value (5.4.4)", "shaft power meter"),
    Column(TORQUE, "kNm", ONE_OF, "Shaft torque, when delivered_power is not given (power = torque x 2 pi rpm / 60)",
           "power by Annex B", "shaft torque meter"),
    Column(RPM, "1/min", REQUIRED, "Shaft speed", "steady state (Annex J)", "shaft power meter"),
    Column(HEADING, "deg", REQUIRED, "Heading, true north", "wind correction (Annex E)", "gyro compass"),
    Column(DRAUGHT_FWD, "m", REQUIRED, "Static draught forward", "trim; curve choice (4.5); depth limit (6.3.2)",
           "noon report or loading computer, held between reports"),
    Column(DRAUGHT_AFT, "m", REQUIRED, "Static draught aft", "as draught_fwd",
           "noon report or loading computer, held between reports"),
    Column(DISPLACEMENT, "t", REQUIRED, "Displacement at these draughts, in seawater, on the same basis as the speed-power curves",
           "curve choice (4.5) and Admiralty correction (5.4.7)",
           "noon report or loading computer, held between reports"),
    Column(REL_WIND_SPEED, "m/s", ONE_OF, "Relative wind speed at the anemometer (preferred by Annex E)",
           "wind correction (Annex G); wind limit (6.3.2)", "anemometer"),
    Column(REL_WIND_DIR, "deg", ONE_OF, "Relative wind direction, 0 = head wind, clockwise from the bow",
           "as relative_wind_speed", "anemometer"),
    Column(TRUE_WIND_SPEED, "m/s", ONE_OF, "True wind speed at the anemometer, if relative wind is not given",
           "as relative_wind_speed (listed as a deviation)", "ship's wind system, or a weather hindcast"),
    Column(TRUE_WIND_DIR, "deg", ONE_OF, "True wind direction the wind comes from, true north",
           "as true_wind_speed", "ship's wind system, or a weather hindcast"),
    Column(WATER_DEPTH, "m", RECOMMENDED, "Water depth, positive; blank where unknown",
           "shallow water limit (6.3.2)", "echo sounder, or a bathymetry grid along the track"),
    Column(WATER_TEMP, "degC", RECOMMENDED, "Seawater temperature", "ice limit, above 2 degC (6.3.2)",
           "sea water temperature sensor, or a sea surface temperature product"),
    Column(AIR_TEMP, "degC", RECOMMENDED, "Air temperature", "air density in the wind correction (Annex E)",
           "ship's sensor or a weather hindcast; 15 degC used if left out (Table 1)"),
    Column(AIR_PRESSURE, "hPa", RECOMMENDED, "Air pressure at sea level", "air density in the wind correction",
           "barometer or a weather hindcast; 1013.25 hPa used if left out (Table 1)"),
    Column(RUDDER, "deg", RECOMMENDED, "Rudder angle", "steady state (Annex J); rudder limit (6.3.2)",
           "rudder angle indicator"),
    Column(WAVE_HEIGHT, "m", OPTIONAL, "Significant wave height", "optional wave limit (outside ISO 19030)",
           "weather hindcast or noon report"),
    Column(SWELL_HEIGHT, "m", OPTIONAL, "Significant swell height", "optional swell limit (outside ISO 19030)",
           "weather hindcast or noon report"),
    Column(LOADING_CONDITION, "text", OPTIONAL, "ballast or laden", "labels in the report", "noon report"),
    Column(LAT, "deg", OPTIONAL, "Latitude, north positive", "kept with the results", "GPS"),
    Column(LON, "deg", OPTIONAL, "Longitude, east positive", "kept with the results", "GPS"),
)

TEMPLATE_COLUMNS = [c.name for c in DATA_COLUMNS]
