# iso19030-performance

Hull and propeller performance of a ship from **one data file**, after
ISO 19030-2:2016. The method gives the speed loss of each sample against the
ship's speed-power curves, and the four ISO 19030 performance indicators with
95 % intervals. It writes tables, figures and a report you can open in a
browser.

You provide two files per ship:

| File | What it holds | Template |
| --- | --- | --- |
| `vessels/<ship>.yaml` | The ship: particulars, wind area, speed-power curves, dry dockings and cleanings | [`templates/vessel_template.yaml`](templates/vessel_template.yaml) |
| `data/<ship>.csv` | The measurements: one row per time step with speed, power, draughts, displacement, wind, depth, water temperature and so on | [`templates/ship_data_template.csv`](templates/ship_data_template.csv), explained in [`templates/DATA_FORMAT.md`](templates/DATA_FORMAT.md) |

The data file combines whatever sources the ship has: a data logger, noon
reports, the loading computer, a weather hindcast, a depth grid. You merge
them into one table first; the code reads only that table and fetches nothing.

The repository comes with a synthetic ship and two years of synthetic data,
so it runs as soon as it is installed.

## Quick start

Python 3.10 or newer.

```bash
git clone <this repository> iso19030-performance
cd iso19030-performance
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .

iso19030 run example_tanker
```

The run takes under a minute. Open `out/example_tanker/report.html` in a
browser. It holds the figures and every table, and can be sent on its own.

## Example output

[`examples/output/example_tanker/`](examples/output/example_tanker) holds the
output of that run, so you can see the results without installing anything:
- [`report.md`](examples/output/example_tanker/report.md), readable on GitHub;
- `report.html`, a single file to download and open in a browser;
- the figures;
- the indicator, daily-value and funnel tables as CSV files.

The large per-point tables (`*.parquet`) are left out.

![Daily speed loss of the synthetic example tanker](examples/output/example_tanker/figures/speed_loss.png)

The daily speed loss of the synthetic tanker under the ISO reference
conditions. Blue is ballast and orange is laden. The black line is the 30-day
rolling mean, and the dashed line marks the hull cleaning.

![Performance indicators of the synthetic example tanker](examples/output/example_tanker/figures/indicators.png)

The indicators with 95 % intervals:
- the in-service performance;
- the effect of the cleaning.

To write the example output again after changing the code:

```bash
iso19030 run example_tanker --out examples/output/example_tanker
```

## Your own ship

```bash
iso19030 new my_ship               # writes vessels/my_ship.yaml from the template
```

1. Fill in `vessels/my_ship.yaml`. Every value marked REQUIRED comes from the
   ship's documents: particulars and the GA drawing for the wind area and
   anemometer height, model tests or sea trials for the speed-power curves.
   Add the dry dockings and hull or propeller cleanings under `events`.
2. Save the ship's data as `data/my_ship.csv` in the template format (see
   [`templates/DATA_FORMAT.md`](templates/DATA_FORMAT.md)).
3. Check the data, then run:

```bash
iso19030 check my_ship             # every column: unit, how much is filled, what is missing
iso19030 run my_ship               # results in out/my_ship/
```

`iso19030 vessels` lists the ships it finds and their data files. Instead of
ship ids you can give paths: `iso19030 run path/to/ship.yaml path/to/data.csv --out results/`.

Ship data and results are ignored by git (`data/` and `out/`), except the
synthetic example. Vessel files are not ignored. Keep a private copy of this
repository for real ships if their particulars are confidential.

## What the data file holds

One row per sample. Required columns: `timestamp` (UTC), `speed_through_water`,
`speed_over_ground`, `shaft_rpm`, `heading`, `draught_fwd`, `draught_aft`
and `displacement`. You also need `delivered_power` (or `shaft_torque`), and
wind as relative (preferred) or true speed and direction.

The other columns are recommended or optional:
- `water_depth` and `water_temperature`;
- `air_temperature` and `air_pressure` (in hPa);
- `rudder_angle`;
- `wave_height` and `swell_wave_height`;
- `loading_condition`;
- `latitude` and `longitude`.

When a recommended column is missing, the run uses the ISO default or skips
that check, and the report lists it. [`templates/DATA_FORMAT.md`](templates/DATA_FORMAT.md)
gives every column with its unit, typical source and unit conversions, and
shows how to merge noon reports into logger data.

## What a run writes

`out/<ship>/` holds the following.

| File | Content |
| --- | --- |
| `report.html` | The report with figures embedded; `report.md` is the same as text |
| `figures/speed_loss.png` | Daily mean speed loss under reference conditions, by loading condition, with a 30-day rolling mean and the events |
| `figures/indicators.png` | The ISO 19030 indicators with 95 % intervals |
| `figures/maintenance_trigger.png` | The maintenance trigger, window by window |
| `figures/data_funnel.png` | Data points left after each filter step |
| `indicators.csv` | In-service performance, maintenance trigger, maintenance effect and dry-docking performance, each with its reference and evaluation periods, point counts and 95 % interval |
| `indicators_by_condition.csv` | The same indicators formed within each loading condition (outside ISO 19030; see below) |
| `daily_values.csv` | Daily mean speed loss and number of points |
| `funnel.csv` | Data points left after each step, with the ISO clause |
| `prepared.parquet`, `reference.parquet`, `blocks.parquet` | Every data point after validation and correction, the reference data set, and the 10-min block statistics |
| `run.json` | Settings, data sources and the deviations from ISO 19030-2 |

## The method

The processing follows ISO 19030-2:2016.

| Step | Clause | What happens |
| --- | --- | --- |
| Compile | 5.4.4, Annexes B and E | Power from torque if needed, mean draught and trim, true wind from relative wind, displacement |
| Validate | 5.4.5, Annexes I and J | 10-min blocks; missing values; Chauvenet outliers; steady-state limits on rpm, speeds and rudder |
| Correct | 5.4.6, Annexes E and G | Wind resistance correction of delivered power, with ITTC 2017 or the ship's own wind coefficients |
| Performance value | 5.4.7, 4.5, Annex K | Reference curve within 5 % displacement and 0.2 % LPP trim; expected speed at the corrected power; speed loss PV (or power increase PPV) |
| Reference conditions | 6.3.2 | Water above 2 °C, true wind up to 7.9 m/s, deep enough water, rudder under 5°, power within the curve |
| Indicators | 6.3.3, 6.3.5 | Dry-docking performance, in-service performance, maintenance trigger, maintenance effect, with day-block bootstrap intervals |

With speed loss as the value, a negative number means the ship is slower than
its reference curve. A negative indicator means the hull and propeller got
worse between the reference and the evaluation period.

Wherever the data or settings depart from ISO 19030-2, the run goes ahead and
lists the departure under "Deviations" in the report. ISO 19030-3 asks for
these to be documented. Examples are sampling slower than 15 s, true wind
taken from a hindcast, or no rudder angle.

**Indicators by loading condition.** If the ballast and laden curves fit the
ship unequally, a change in the share of ballast sailing moves the pooled
indicator by itself. The run therefore also forms each indicator within each
loading condition, ballast against ballast and laden against laden, and
combines them. This is outside ISO 19030. It is reported beside the ISO
indicators and never replaces them.

## Options

`iso19030 run --help` lists them all. The main ones are:

| Option | Default | Effect |
| --- | --- | --- |
| `--start`, `--end` | whole file | Period to read (UTC) |
| `--value` | `speed_loss` | `power_increase` uses the Annex K power increase instead |
| `--data-points` | `samples` | `blocks` uses 10-min block means as data points |
| `--missing-depth` | `fail` | `pass` keeps rows with blank depth (deep water beyond the echo sounder, NOTE 1 of 6.3.2) |
| `--missing-water-temperature` | `fail` | `pass` keeps rows with blank water temperature |
| `--wind-source` | `auto` | `relative` or `true` to force one wind source |
| `--max-wave-height`, `--max-swell-height` | off | Extra wave limits as a sensitivity (outside ISO 19030) |
| `--displacement-tolerance`, `--trim-tolerance` | 0.05, 0.002 | Curve tolerances (4.5); changes are listed as deviations |
| `--bootstrap` | 200 | Bootstrap draws for the 95 % intervals; 0 skips them |

## From Python

```python
from iso19030 import Options, Pipeline, Vessel, load_data

vessel = Vessel.from_yaml("vessels/example_tanker.yaml")
data = load_data("data/example_tanker.csv.gz", start="2024-01-01")
result = Pipeline(vessel, Options(bootstrap=0)).run(data)

print(result.indicators[["indicator", "event", "value_pp", "ci_low", "ci_high"]])
result.save("out/example_tanker")
```

## The synthetic example

`vessels/example_tanker.yaml` describes a made-up tanker of about Aframax
size. `data/example_tanker.csv.gz` holds two years of 5-minute samples
(2024 to 2025, about 209,000 rows, every template column filled). It was
written by [`examples/make_example_data.py`](examples/make_example_data.py)
with a known fouling trend:

- the ship leaves dry dock on 29 Dec 2023 with a clean hull;
- fouling lowers its speed at a given power by about 3.5 % in the first year;
- a hull cleaning and propeller polish on 15 Mar 2025 removes 70 % of the
  fouling, which then builds up again.

The data also hold the problems of real data:
- ballast and laden voyages, with port calls between them;
- wind, waves and currents, with shallow water near the ports;
- manoeuvring, noise, spikes and logger outages;
- a few days without water temperature;
- some part-laden voyages that no reference curve fits;
- a ballast curve that is 1 % pessimistic.

A run recovers the fouling trend:
- the maintenance trigger falls to about −2.9 percentage points before the
  cleaning;
- the maintenance effect of the cleaning is about +2.1 percentage points;
- the funnel shows each filter at work.

None of these numbers describe a real ship.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

The tests use synthetic voyages with a known speed loss. They check:
- the physics of each step;
- the indicators;
- reading the data file;
- the command line on the example.

## What is not included

- **The ISO 19030 standards.** They are sold by ISO and are not part of this
  repository. The code cites clause numbers so that each step can be checked
  against them.
- **Weather and depth data.** Put them in the data file (see
  [`templates/DATA_FORMAT.md`](templates/DATA_FORMAT.md)).

## References

- ISO 19030-1:2016, *Ships and marine technology — Measurement of changes in
  hull and propeller performance — Part 1: General principles*.
- ISO 19030-2:2016, *Part 2: Default method*. This is the method the package
  implements; clause numbers in the code and the report refer to it.
- ISO 19030-3:2016, *Part 3: Alternative methods*. The deviations listed in
  each report are the departures to document under this part.
- ITTC Recommended Procedure 7.5-04-01-01.1 (2017), *Preparation, conduct and
  analysis of speed/power trials*. It is the source of the wind resistance
  coefficients in `src/iso19030/data/`.

## Repository layout

```
src/iso19030/        the package: schema, io, blocks, wind, curves, performance, reference, indicators,
                     pipeline, plots, report, registry, cli
templates/           vessel file template, data file template, DATA_FORMAT.md
vessels/             vessel files, one per ship (example_tanker.yaml)
data/                ship data files, one per ship (only the synthetic example is kept in git)
examples/            make_example_data.py, which wrote the synthetic data, and output/, the results of the example
tests/               unit and end-to-end tests on synthetic data
out/                 results (not kept in git)
```
