# iso19030-performance

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-257de0)
![Method: ISO 19030-2:2016](https://img.shields.io/badge/method-ISO%2019030--2%3A2016-257de0)
![Synthetic example included](https://img.shields.io/badge/example-synthetic%20tanker-f47230)

**How much has fouling slowed your ship, and what did the last cleaning or dry
docking buy back?** This package answers both from **one data file**, after
ISO 19030-2:2016. It gives the speed loss of each sample against the ship's
speed-power curves and the four ISO 19030 performance indicators with 95 %
intervals, and writes tables, figures and a report you can open in a browser.

Developed by **Dr Furkan Tornaci** at the **Oldendorff Research Centre for
Sustainable Shipping (ORC)**, University of Strathclyde, as part of the centre's
research on ship hull and propeller performance.

![Daily speed loss of the synthetic example tanker](examples/output/example_tanker/figures/speed_loss.png)

*Three years of a synthetic tanker: fouling builds up, a hull cleaning wins
part of the speed back, and a dry docking with a better coating restores it.*

[Quick start](#quick-start) ·
[Example output](#example-output) ·
[Your own ship](#your-own-ship) ·
[Events](#events-dry-dockings-and-maintenance) ·
[Data sources](#where-to-get-what-the-ship-does-not-log) ·
[Method](#the-method) ·
[About](#about) ·
[How to cite](#how-to-cite)

You provide two files per ship:

| File | What it holds | Template |
| --- | --- | --- |
| `vessels/<ship>.yaml` | The ship: particulars, wind area, speed-power curves, dry dockings and cleanings | [`templates/vessel_template.yaml`](templates/vessel_template.yaml) |
| `data/<ship>.csv` | The measurements: one row per time step with speed, power, draughts, displacement, wind, depth, water temperature and so on | [`templates/ship_data_template.csv`](templates/ship_data_template.csv), explained in [`templates/DATA_FORMAT.md`](templates/DATA_FORMAT.md) |

The data file combines whatever sources the ship has: a data logger, noon
reports, the loading computer, a weather hindcast, a depth grid. You merge
them into one table first; the code reads only that table and fetches nothing.

The repository comes with a synthetic ship and three years of synthetic data,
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

The figure at the top is the daily speed loss under the ISO reference
conditions. Blue is ballast and orange is laden. The black line is the 90-day
rolling mean, restarted at every event. Each grey band is a dry docking and
the first 3 months of sailing after it: the one in December 2023 that the data
start from, and the one in December 2025 that puts on the better coating.
Those 3 months are the reference of the maintenance trigger, and the dashed
line in each band marks their mean (−1.0 % after the 2023 docking, −0.3 %
after the 2025 one), so every later point can be read against it. The dashed
vertical line marks the hull cleaning.

![Performance indicators of the synthetic example tanker](examples/output/example_tanker/figures/indicators.png)

The indicators with 95 % intervals:
- the dry-docking performance: the year after the 2025 docking against the
  year after the 2023 one;
- the in-service performance after the 2023 docking;
- the effect of the cleaning.

![Maintenance trigger of the synthetic example tanker](examples/output/example_tanker/figures/maintenance_trigger.png)

The maintenance trigger, one line per dry-docking interval. It falls as the
hull fouls, jumps back at the cleaning, and starts again from the new
reference after the second docking.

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
   List the dry dockings and hull or propeller cleanings under `events` (see
   [Events](#events-dry-dockings-and-maintenance)).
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

## Events: dry dockings and maintenance

Every indicator compares an evaluation period with a reference period, and the
events in the vessel file set those periods. List each dry docking and each
hull cleaning or propeller polishing under `events`, as in the example:

```yaml
events:
  - {kind: dry_dock, start: 2023-12-10, end: 2023-12-28, label: Dry docking 2023}
  - {kind: hull_clean_propeller_polish, start: 2025-03-15, label: Hull cleaning and propeller polishing}
  - {kind: dry_dock, start: 2025-12-10, end: 2025-12-31, label: Dry docking 2025 (new coating)}
```

| Field | Meaning |
| --- | --- |
| `kind` | `dry_dock`, or any other word for maintenance in service: `hull_clean`, `propeller_polish`, `hull_clean_propeller_polish` |
| `start`, `end` | The first and last day out of service. A one-day job needs only `start` |
| `label` | The name shown in the tables, the report and the figures |

A dry docking starts a new interval, and each period starts on the day after
an event ends. The run forms every indicator that the events and the data
allow (ISO 19030-2, 6.3.3):

| Indicator | Reference period | Evaluation period | Formed when |
| --- | --- | --- | --- |
| Dry-docking performance | The year after each earlier dry docking | The year after the latest dry docking | Two dry dockings lie in the data |
| In-service performance | The first year after a dry docking | The rest of the interval, up to the next docking | The interval runs past its first year |
| Maintenance trigger | The first 3 months after a dry docking | A 3-month window, moved on every 30 days | From 6 months after the docking |
| Maintenance effect | The 3 months before a cleaning or polishing | The 3 months after it | The data cover both sides of the event |

![Indicator periods of the synthetic example tanker](examples/output/example_tanker/figures/indicator_periods.png)

Each run draws its periods like this (`figures/indicator_periods.png`), so you
can see at a glance which events set which comparison. Some rules follow from
the table:
- periods shorter than the standard asks (a year, or 3 months) are still
  computed, with a note in the table and the report;
- maintenance-effect periods stop at a neighbouring event, so that each covers
  one hull condition;
- a dry docking more than 3 months before the data begin leaves no reference
  period in the data, so its interval gives no in-service performance or
  maintenance trigger.

An event you learn of later is one more line in the vessel file and a new run.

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

## Where to get what the ship does not log

ISO 19030-2 asks for values measured on board. Where a ship has no sensor,
these sources can fill the column. Look each value up at the sample's time and
position; hourly values serve samples of any interval.

| Column | Source | Access |
| --- | --- | --- |
| `air_temperature`, `air_pressure` | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api): the ERA5 reanalysis, hourly, from 1940, about five days behind | Free for non-commercial use without sign-up, 10,000 calls a day. Commercial use needs a paid plan that includes the historical API |
| | [ERA5 from the Copernicus Climate Data Store](https://cds.climate.copernicus.eu): hourly, 0.25° grid | Free account. CC-BY 4.0 licence, so commercial use is allowed with credit. Requests wait in a queue, often for hours |
| `water_temperature` | [Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api): sea surface temperature, hourly, 0.5° grid, from late 2022 | As Open-Meteo above |
| | ERA5 sea surface temperature (Copernicus Climate Data Store) | As ERA5 above; covers the years before 2022 |
| | [Copernicus Marine Service](https://marine.copernicus.eu), OSTIA: daily, 0.05° grid | Free account |
| `wave_height`, `swell_wave_height` | Open-Meteo Marine API, or ERA5 ocean waves (0.5° grid) | As above |
| `water_depth` | [GEBCO](https://www.gebco.net) global grid (15 arc-seconds), or [NOAA ETOPO](https://www.ncei.noaa.gov/products/etopo-global-relief-model) | Free download |
| `draught_fwd`, `draught_aft`, `displacement`, `loading_condition` | Noon reports, draught gauges, the loading computer, the hydrostatic tables | The ship operator |
| Speed-power curves (vessel file) | Model tests or sea trials | The shipyard or the ship owner |

Wind should come from the ship's own anemometer, as the wind correction of
ISO 19030-2 assumes. True wind from a hindcast can stand in; the run lists it
as a deviation. [`templates/DATA_FORMAT.md`](templates/DATA_FORMAT.md#combining-sources-into-one-file)
shows how to merge these sources with the logger data.

## What a run writes

`out/<ship>/` holds the following.

| File | Content |
| --- | --- |
| `report.html` | The report with figures embedded; `report.md` is the same as text |
| `figures/speed_loss.png` | Daily mean speed loss under reference conditions, by loading condition, with a 90-day rolling mean, the events, and each dry docking shaded with the 3 months after it and their mean |
| `figures/indicators.png` | The ISO 19030 indicators with 95 % intervals |
| `figures/maintenance_trigger.png` | The maintenance trigger, window by window, one line per dry-docking interval |
| `figures/indicator_periods.png` | The reference and evaluation periods of each indicator, with the events that set them |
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
indicators and never replaces them. The synthetic example below shows the
case.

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
size. `data/example_tanker.csv.gz` holds three years of 5-minute samples
(2024 to 2026, about 314,000 rows, every template column filled). It was
written by [`examples/make_example_data.py`](examples/make_example_data.py)
with a known fouling history:

- the ship leaves dry dock on 29 Dec 2023 with a clean hull;
- fouling lowers its speed at a given power by about 3.5 % in the first year;
- a hull cleaning and propeller polish on 15 Mar 2025 removes 70 % of the
  fouling, which then builds up again;
- a second dry docking, 10 to 31 Dec 2025, leaves a clean hull with a better
  coating, which fouls to at most 4 % instead of 6 %.

The data also hold the problems of real data:
- ballast and laden voyages, with port calls between them;
- wind, waves and currents, with shallow water near the ports;
- manoeuvring, noise, spikes and logger outages;
- a few days without water temperature;
- some part-laden voyages that no reference curve fits;
- a ballast curve that is 1 % pessimistic.

A run recovers the history. The table sets each indicator, in percentage
points, against the change built into the data over the same data points.

| Indicator | ISO, pooled | By loading condition | Built in |
| --- | ---: | ---: | ---: |
| Dry-docking performance, 2025 docking | +0.74 | +0.73 | +0.65 |
| In-service performance, 2023 docking | −0.46 | −0.47 | −0.55 |
| Maintenance trigger, last window before the cleaning | −1.94 | −2.62 | −2.71 |
| Maintenance effect of the cleaning | +1.61 | +2.11 | +2.00 |

The pooled trigger before the cleaning and the pooled cleaning effect fall
short of the built-in change. The months before the cleaning were 87 % in
ballast, against 41 % in the reference period, and the ballast curve is 1 %
pessimistic, so the change of mix hides part of the fouling. Formed within
each loading condition, every indicator comes within about 0.1 pp of the
built-in change. The funnel shows each filter at work: 141,424 of the 313,847
rows remain as reference data points.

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
- **Weather and depth data.** Put them in the data file; see
  [where to get them](#where-to-get-what-the-ship-does-not-log).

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

## About

iso19030-performance was developed by **Dr Furkan Tornaci** at the
**Oldendorff Research Centre for Sustainable Shipping (ORC)**, Department of
Naval Architecture, Ocean and Marine Engineering, University of Strathclyde,
Glasgow, United Kingdom, as part of the centre's research on ship hull and
propeller performance. It turns the default method of ISO 19030-2 into a tool
that runs on any ship with a data logger, and documents every departure from
the standard.

## How to cite

If you use the code or its results in a report, a presentation or a paper,
please cite the software:

> Tornaci, F., Uzun, D., Koksal, O., Turan, O., & Atlar, M. (2026).
> *iso19030-performance: Hull and propeller performance analysis based on
> ISO 19030-2* (Version 0.2.0) [Computer software]. Oldendorff Research
> Centre for Sustainable Shipping, University of Strathclyde.
> https://github.com/FurkanTornaci/iso19030-performance

```bibtex
@software{tornaci_iso19030_performance_2026,
  author       = {Tornaci, Furkan and Uzun, Dogancan and Koksal, Ozge and Turan, Osman and Atlar, Mehmet},
  title        = {{iso19030-performance}: Hull and propeller performance analysis based on {ISO} 19030-2},
  year         = {2026},
  version      = {0.2.0},
  organization = {Oldendorff Research Centre for Sustainable Shipping, University of Strathclyde},
  url          = {https://github.com/FurkanTornaci/iso19030-performance}
}
```

Give the version you used; each report states it in its first lines. If your
LaTeX style does not know `@software`, use `@misc`.

The method comes from the standard, so please cite it as well:

> International Organization for Standardization. (2016). *Ships and marine
> technology — Measurement of changes in hull and propeller performance —
> Part 2: Default method* (ISO Standard No. 19030-2:2016).

The same details are in [`CITATION.cff`](CITATION.cff), which GitHub reads for
its "Cite this repository" button.
