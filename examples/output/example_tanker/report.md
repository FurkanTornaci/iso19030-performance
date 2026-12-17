# ISO 19030 analysis: Example Tanker (synthetic)

Run 2026-12-17 09:49 UTC with iso19030 0.2.0. Performance value: speed loss PV (%), 5.4.7.

## Figures

![Daily mean performance value under reference conditions, by reference curve, with a rolling mean and the vessel's events.](figures/speed_loss.png)

*Daily mean performance value under reference conditions, by reference curve, with a rolling mean and the vessel's events.*

![ISO 19030 performance indicators with 95 % intervals.](figures/indicators.png)

*ISO 19030 performance indicators with 95 % intervals.*

![Maintenance trigger over time.](figures/maintenance_trigger.png)

*Maintenance trigger over time.*

![The reference and evaluation periods of each indicator, set by the dry dockings and maintenance events.](figures/indicator_periods.png)

*The reference and evaluation periods of each indicator, set by the dry dockings and maintenance events.*

![Data points left after each step of the method.](figures/data_funnel.png)

*Data points left after each step of the method.*

## Data

- Period: 2024-01-01 00:00 to 2026-12-31 23:55 UTC
- Files: 1
- Median sampling interval: 300 s (ISO 19030-2 asks for 15 s or less)
- Data points: samples
- Delivered power: delivered power column
- Wind: relative wind, true wind by Annex E; displacement: data file
- Water depth: data file; water temperature: data file; air temperature and pressure: data file

## Data funnel

| Step | Clause | Data points | Share of retrieved |
| --- | --- | ---: | ---: |
| Rows in the data file | 5.4.4 | 313,847 | 100.0 % |
| Under way: SOG at least 3 kn and power above 0 | screen | 264,214 | 84.2 % |
| Complete data points (no missing value) | 5.4.5 | 262,773 | 83.7 % |
| No outlier by Chauvenet's criterion | 5.4.5, Annex I | 262,731 | 83.7 % |
| In a steady 10-min block (validated data set) | Annex J | 204,688 | 65.2 % |
| Water temperature above 2 degC | 6.3.2 | 204,688 | 65.2 % |
| True wind 0 to 7.9 m/s at reference height | 6.3.2 | 169,476 | 54.0 % |
| Water depth above max(3 sqrt(B T_M), 2.75 V^2/g) | 6.3.2 | 166,984 | 53.2 % |
| Absolute rudder angle below 5 deg | 6.3.2 | 166,984 | 53.2 % |
| Displacement and trim within the tolerance of a reference curve | 4.5, 6.3.2 | 141,427 | 45.1 % |
| Corrected power within the range of that curve | 6.3.2 | 141,424 | 45.1 % |

## Performance indicators

With speed loss as the value, a negative value means the hull and propeller performed worse in the evaluation period than in the reference period.

| Indicator | Event | Value (pp) | 95 % interval | Reference | Evaluation | Notes |
| --- | --- | ---: | --- | --- | --- | --- |
| dry docking performance | Dry docking 2025 (new coating) | +0.74 | +0.58 to +0.90 | 2023-12-29 to 2024-12-28 (n=44,932) | 2026-01-01 to 2027-01-01 (n=49,832) |  |
| in service performance | Dry docking 2023 | -0.46 | -0.63 to -0.30 | 2023-12-29 to 2024-12-28 (n=44,932) | 2024-12-28 to 2025-12-10 (n=46,660) | evaluation period 2024-12-28 to 2025-12-10 is shorter than 365 days |
| maintenance trigger | window ending 2024-06-26 | -0.65 | -1.03 to -0.24 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-03-28 to 2024-06-26 (n=11,385) |  |
| maintenance trigger | window ending 2024-07-26 | -0.96 | -1.31 to -0.59 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-04-27 to 2024-07-26 (n=10,652) |  |
| maintenance trigger | window ending 2024-08-25 | -1.19 | -1.52 to -0.81 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-05-27 to 2024-08-25 (n=14,486) |  |
| maintenance trigger | window ending 2024-09-24 | -1.36 | -1.71 to -1.00 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-06-26 to 2024-09-24 (n=14,585) |  |
| maintenance trigger | window ending 2024-10-24 | -1.64 | -1.97 to -1.27 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-07-26 to 2024-10-24 (n=15,360) |  |
| maintenance trigger | window ending 2024-11-23 | -1.73 | -2.06 to -1.35 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-08-25 to 2024-11-23 (n=11,623) |  |
| maintenance trigger | window ending 2024-12-23 | -1.88 | -2.19 to -1.52 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-09-24 to 2024-12-23 (n=8,439) |  |
| maintenance trigger | window ending 2025-01-22 | -1.85 | -2.13 to -1.48 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-10-24 to 2025-01-22 (n=5,892) |  |
| maintenance trigger | window ending 2025-02-21 | -1.90 | -2.20 to -1.53 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-11-23 to 2025-02-21 (n=6,200) |  |
| maintenance trigger | window ending 2025-03-23 | -1.94 | -2.38 to -1.56 | 2023-12-29 to 2024-03-28 (n=9,530) | 2024-12-23 to 2025-03-23 (n=6,876) |  |
| maintenance trigger | window ending 2025-04-22 | -1.20 | -1.65 to -0.79 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-01-22 to 2025-04-22 (n=8,316) |  |
| maintenance trigger | window ending 2025-05-22 | -0.92 | -1.33 to -0.50 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-02-21 to 2025-05-22 (n=10,717) |  |
| maintenance trigger | window ending 2025-06-21 | -0.70 | -1.02 to -0.33 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-03-23 to 2025-06-21 (n=13,372) |  |
| maintenance trigger | window ending 2025-07-21 | -0.95 | -1.27 to -0.62 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-04-22 to 2025-07-21 (n=14,814) |  |
| maintenance trigger | window ending 2025-08-20 | -1.16 | -1.46 to -0.75 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-05-22 to 2025-08-20 (n=16,221) |  |
| maintenance trigger | window ending 2025-09-19 | -1.44 | -1.77 to -1.10 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-06-21 to 2025-09-19 (n=15,518) |  |
| maintenance trigger | window ending 2025-10-19 | -1.73 | -2.02 to -1.31 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-07-21 to 2025-10-19 (n=14,809) |  |
| maintenance trigger | window ending 2025-11-18 | -2.02 | -2.35 to -1.69 | 2023-12-29 to 2024-03-28 (n=9,530) | 2025-08-20 to 2025-11-18 (n=14,757) |  |
| maintenance trigger | window ending 2026-06-30 | -0.63 | -0.86 to -0.41 | 2026-01-01 to 2026-04-01 (n=7,956) | 2026-04-01 to 2026-06-30 (n=13,877) |  |
| maintenance trigger | window ending 2026-07-30 | -0.81 | -1.06 to -0.61 | 2026-01-01 to 2026-04-01 (n=7,956) | 2026-05-01 to 2026-07-30 (n=14,146) |  |
| maintenance trigger | window ending 2026-08-29 | -1.01 | -1.29 to -0.81 | 2026-01-01 to 2026-04-01 (n=7,956) | 2026-05-31 to 2026-08-29 (n=16,239) |  |
| maintenance trigger | window ending 2026-09-28 | -1.24 | -1.48 to -1.02 | 2026-01-01 to 2026-04-01 (n=7,956) | 2026-06-30 to 2026-09-28 (n=15,509) |  |
| maintenance trigger | window ending 2026-10-28 | -1.31 | -1.57 to -1.06 | 2026-01-01 to 2026-04-01 (n=7,956) | 2026-07-30 to 2026-10-28 (n=12,275) |  |
| maintenance trigger | window ending 2026-11-27 | -1.60 | -1.85 to -1.34 | 2026-01-01 to 2026-04-01 (n=7,956) | 2026-08-29 to 2026-11-27 (n=11,748) |  |
| maintenance trigger | window ending 2026-12-27 | -1.77 | -1.99 to -1.52 | 2026-01-01 to 2026-04-01 (n=7,956) | 2026-09-28 to 2026-12-27 (n=11,820) |  |
| maintenance effect | Hull cleaning and propeller polishing | +1.61 | +1.39 to +1.85 | 2024-12-15 to 2025-03-15 (n=6,155) | 2025-03-16 to 2025-06-14 (n=13,010) |  |

## Indicators by loading condition (outside ISO 19030)

Each indicator formed separately within every reference curve: ballast against ballast, laden against laden. A change in the share of ballast and laden sailing does not move these values. Read them beside the ISO indicators above. A curve is left out (—) when it has fewer than 100 points on 3 days in one period.

| Indicator | Event | ballast (pp, 95 %) | laden (pp, 95 %) |
| --- | --- | --- | --- |
| dry docking performance | Dry docking 2025 (new coating) | +0.77 (+0.58 to +0.97) | +0.69 (+0.50 to +0.94) |
| in service performance | Dry docking 2023 | -0.51 (-0.73 to -0.32) | -0.43 (-0.61 to -0.18) |
| maintenance trigger | window ending 2024-06-26 | -0.83 (-0.98 to -0.68) | -0.50 (-0.94 to -0.01) |
| maintenance trigger | window ending 2024-07-26 | -1.08 (-1.24 to -0.92) | -1.12 (-1.57 to -0.64) |
| maintenance trigger | window ending 2024-08-25 | -1.24 (-1.39 to -1.09) | -1.19 (-1.61 to -0.71) |
| maintenance trigger | window ending 2024-09-24 | -1.57 (-1.72 to -1.42) | -1.36 (-1.82 to -0.84) |
| maintenance trigger | window ending 2024-10-24 | -1.87 (-2.02 to -1.70) | -1.51 (-1.90 to -0.93) |
| maintenance trigger | window ending 2024-11-23 | -2.12 (-2.28 to -1.98) | -1.62 (-1.99 to -1.12) |
| maintenance trigger | window ending 2024-12-23 | -2.47 (-2.68 to -2.30) | -1.67 (-2.05 to -1.21) |
| maintenance trigger | window ending 2025-01-22 | -2.65 (-2.78 to -2.49) | — |
| maintenance trigger | window ending 2025-02-21 | -2.70 (-2.84 to -2.56) | — |
| maintenance trigger | window ending 2025-03-23 | -2.51 (-2.82 to -2.20) | -2.90 (-3.35 to -2.42) |
| maintenance trigger | window ending 2025-04-22 | -1.79 (-2.23 to -1.45) | -0.99 (-1.84 to -0.19) |
| maintenance trigger | window ending 2025-05-22 | -1.25 (-1.63 to -0.89) | -0.77 (-1.32 to -0.20) |
| maintenance trigger | window ending 2025-06-21 | -0.95 (-1.11 to -0.80) | -0.52 (-0.89 to -0.13) |
| maintenance trigger | window ending 2025-07-21 | -1.25 (-1.42 to -1.09) | -0.76 (-1.13 to -0.30) |
| maintenance trigger | window ending 2025-08-20 | -1.46 (-1.59 to -1.30) | -1.01 (-1.44 to -0.59) |
| maintenance trigger | window ending 2025-09-19 | -1.76 (-1.95 to -1.59) | -1.25 (-1.59 to -0.75) |
| maintenance trigger | window ending 2025-10-19 | -2.12 (-2.30 to -1.94) | -1.48 (-1.87 to -0.99) |
| maintenance trigger | window ending 2025-11-18 | -2.32 (-2.48 to -2.19) | -1.79 (-2.20 to -1.23) |
| maintenance trigger | window ending 2026-06-30 | -0.78 (-1.02 to -0.54) | -0.53 (-0.67 to -0.38) |
| maintenance trigger | window ending 2026-07-30 | -0.96 (-1.21 to -0.64) | -0.79 (-0.97 to -0.66) |
| maintenance trigger | window ending 2026-08-29 | -1.12 (-1.35 to -0.82) | -1.03 (-1.18 to -0.89) |
| maintenance trigger | window ending 2026-09-28 | -1.24 (-1.48 to -0.94) | -1.25 (-1.41 to -1.09) |
| maintenance trigger | window ending 2026-10-28 | -1.40 (-1.67 to -1.15) | -1.42 (-1.56 to -1.29) |
| maintenance trigger | window ending 2026-11-27 | -1.69 (-1.96 to -1.40) | -1.59 (-1.73 to -1.43) |
| maintenance trigger | window ending 2026-12-27 | -1.85 (-2.13 to -1.59) | -1.74 (-1.89 to -1.61) |
| maintenance effect | Hull cleaning and propeller polishing | +2.00 (+1.85 to +2.16) | +2.39 (+2.12 to +2.65) |

## Reference data points by curve and loading condition

| Curve | ballast | laden |
| --- | ---: | ---: |
| ballast | 69,396 | 0 |
| laden | 0 | 72,028 |

## Deviations from ISO 19030-2 to document under ISO 19030-3

- Sampling interval is 300 s; ISO 19030-2 Table 2 asks for 15 s or less (ISO 19030-3, 5.2).

## Sources of ship data

- particulars: synthetic example, not a real ship
- wind: ITTC 7.5-04-01-01.1 (2017) coefficients for a tanker, ballast and laden
- curves: synthetic, for the example only
- data: examples/make_example_data.py (known fouling trend, see README)
