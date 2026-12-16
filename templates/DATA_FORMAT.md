# The ship data file

The method reads **one data file per ship**. Each row is one sample (one time
step), and each row holds everything known at that time: speed, power,
draughts, displacement, wind, depth, water temperature and so on.

Ships keep these values in different places. The shaft power and speeds come
from a data logger, the draughts and loading condition from noon reports or
the loading computer, and the waves perhaps from a weather service. Combine
them into this one table before the run. The code never needs to know where a
value came from. Keep that record yourself under `sources` in the vessel file.

`ship_data_template.csv` beside this file has the header and three example
rows. `data/example_tanker.csv.gz` is a full synthetic example covering every
column.

## File

- **Name and place:** `data/<ship id>.csv`, where the ship id is the name of
  the vessel file `vessels/<ship id>.yaml`. A gzipped `.csv.gz` or a
  `.parquet` file works too. So does a folder `data/<ship id>/` of files with
  the same columns, for example one file a year.
- **Separator:** comma. Use a full stop as the decimal mark. The first row is
  the header with the column names below, in any order.
- **Time:** the `timestamp` column holds UTC times in ISO 8601, e.g.
  `2024-06-12T01:25:00Z`. Convert ship's time to UTC first.
- **Sampling:** any regular interval. ISO 19030-2 asks for 15 s or less. Longer
  intervals (1 min, 5 min) are accepted and listed in the report as a
  deviation.
- **Unknown values:** leave the cell blank. Never write 0 or -999 for "not known".
- **Extra columns:** they are kept but not used.

## Columns

Need:
- **required:** the run stops without it.
- **one of:** give one of the alternatives.
- **recommended:** without it a check is skipped or an ISO default is used, and
  the report says so.
- **optional:** adds extra checks or labels.

| Column | Unit | Need | Meaning | Typical source |
| --- | --- | --- | --- | --- |
| `timestamp` | UTC | required | Time of the sample, ISO 8601 | data logger |
| `speed_through_water` | kn | required | Speed through water | speed log |
| `speed_over_ground` | kn | required | Speed over ground | GPS |
| `delivered_power` | kW | one of | Delivered (shaft) power | shaft power meter |
| `shaft_torque` | kNm | one of | Shaft torque, used when `delivered_power` is blank (P = Q · 2π n / 60, Annex B) | shaft torque meter |
| `shaft_rpm` | 1/min | required | Shaft speed | shaft power meter |
| `heading` | deg | required | Heading, true north | gyro compass |
| `draught_fwd` | m | required | Static draught forward | noon report or loading computer, held until the next report |
| `draught_aft` | m | required | Static draught aft | as `draught_fwd` |
| `displacement` | t | required | Displacement at these draughts | noon report or loading computer, held until the next report |
| `relative_wind_speed` | m/s | one of | Relative wind speed at the anemometer (preferred, Annex E) | anemometer |
| `relative_wind_direction` | deg | one of | Relative wind direction, 0 = head wind, clockwise from the bow | anemometer |
| `true_wind_speed` | m/s | one of | True wind speed at the anemometer, if relative wind is not given | ship's wind system or a weather hindcast |
| `true_wind_direction` | deg | one of | Direction the true wind comes from, true north | as `true_wind_speed` |
| `water_depth` | m | recommended | Water depth below the surface, positive | echo sounder, or a bathymetry grid at the ship's position |
| `water_temperature` | degC | recommended | Seawater temperature | sea water temperature sensor, or a sea surface temperature product |
| `air_temperature` | degC | recommended | Air temperature. The ISO default of 15 degC is used if blank | ship's sensor or a weather hindcast |
| `air_pressure` | **hPa** | recommended | Air pressure at sea level. The ISO default of 1013.25 hPa is used if blank | barometer or a weather hindcast |
| `rudder_angle` | deg | recommended | Rudder angle | rudder angle indicator |
| `wave_height` | m | optional | Significant wave height (wind sea and swell) | weather hindcast or noon report |
| `swell_wave_height` | m | optional | Significant swell height | weather hindcast or noon report |
| `loading_condition` | text | optional | `ballast` or `laden` (any words work; they label the report) | noon report |
| `latitude` | deg | optional | Latitude, north positive | GPS |
| `longitude` | deg | optional | Longitude, east positive | GPS |

The wind columns are needed as a pair: speed and direction, relative or true.
Relative wind is preferred, because ISO 19030-2 Annex E computes the true wind
from it. Using true wind from another source is allowed and is listed as a
deviation.

**Twin-screw ships:** set `twin_screw: true` in the vessel file. Then give
`delivered_power_port`, `delivered_power_stbd`, `shaft_rpm_port` and
`shaft_rpm_stbd` in place of `delivered_power` and `shaft_rpm`. Instead of the
power columns you may give `shaft_torque_port` and `shaft_torque_stbd`.

**Ice:** an optional `in_ice` column (1 = trading in ice) removes those rows
under 6.3.2.

## Units that often need converting

| You have | Column wants | Do |
| --- | --- | --- |
| wind in knots | m/s | multiply by 0.514444 |
| power in MW | kW | multiply by 1000 |
| torque in Nm | kNm | divide by 1000 |
| air pressure in Pa or mbar | hPa | Pa: divide by 100; mbar is already hPa |
| draughts in cm | m | divide by 100 |
| local ship's time | UTC | subtract the zone offset of the ship's clock |

## Combining sources into one file

1. **Logger data.** Put all logger channels on one time base, for example
   1-minute means. Average angles (heading, wind direction) as vectors, not as
   plain numbers: 359° and 1° average to 0°, not 180°.
2. **Noon reports or loading computer.** Draughts, displacement and loading
   condition change only in port. Give every row the values of the latest
   report before it, typically the departure report of the voyage. In pandas:

   ```python
   import pandas as pd

   log = pd.read_csv("logger.csv", parse_dates=["timestamp"]).sort_values("timestamp")
   noon = pd.read_csv("noon_reports.csv", parse_dates=["timestamp"]).sort_values("timestamp")
   static = noon[["timestamp", "draught_fwd", "draught_aft", "displacement", "loading_condition"]]
   ship = pd.merge_asof(log, static, on="timestamp", direction="backward")
   ship.to_csv("data/my_ship.csv", index=False)
   ```

3. **Weather and depth, where the ship has no sensor.** Use a weather hindcast
   (ERA5, Open-Meteo or a commercial service) for air temperature, air
   pressure, waves and true wind. Use a bathymetry grid such as GEBCO for
   water depth. Read each at the ship's time and position. Hourly hindcast
   values may be interpolated in time.
4. **Check the result** with `iso19030 check <ship id>`. It lists every column
   with its unit, how much of it is filled, and what is still missing before a
   run can start.

## Notes on particular columns

- **Water depth beyond the echo sounder's range** is often logged as blank. By
  default such rows fail the shallow water test. If your blanks mean "deep",
  run with `--missing-depth pass`, as NOTE 1 of ISO 19030-2 6.3.2 allows.
- **Draughts** are the static draughts read in port, not dynamic readings
  under way.
- **Displacement** must be on the same basis as the speed-power curves
  (usually in seawater, in tonnes). It picks the reference curve (within 5 %)
  and scales the expected speed (Formula 1 of ISO 19030-2). If a source gives
  only draughts, convert them with the ship's hydrostatic tables before
  writing the file.
- **Wave height** is not part of ISO 19030. It is used only when a wave limit
  is asked for (`--max-wave-height`), as a sensitivity check.
