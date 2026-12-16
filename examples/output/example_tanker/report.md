# ISO 19030 analysis: Example Tanker (synthetic)

Run 2026-12-16 21:08 UTC with iso19030 0.2.0. Performance value: speed loss PV (%), 5.4.7.

## Figures

![Daily mean performance value under reference conditions, by reference curve, with a rolling mean and the vessel's events.](figures/speed_loss.png)

*Daily mean performance value under reference conditions, by reference curve, with a rolling mean and the vessel's events.*

![ISO 19030 performance indicators with 95 % intervals.](figures/indicators.png)

*ISO 19030 performance indicators with 95 % intervals.*

![Maintenance trigger over time.](figures/maintenance_trigger.png)

*Maintenance trigger over time.*

![Data points left after each step of the method.](figures/data_funnel.png)

*Data points left after each step of the method.*

## Data

- Period: 2024-01-01 00:00 to 2025-12-31 23:55 UTC
- Files: 1
- Median sampling interval: 300 s (ISO 19030-2 asks for 15 s or less)
- Data points: samples
- Delivered power: delivered power column
- Wind: relative wind, true wind by Annex E; displacement: data file
- Water depth: data file; water temperature: data file; air temperature and pressure: data file

## Data funnel

| Step | Clause | Data points | Share of retrieved |
| --- | --- | ---: | ---: |
| Rows in the data file | 5.4.4 | 208,829 | 100.0 % |
| Under way: SOG at least 3 kn and power above 0 | screen | 178,398 | 85.4 % |
| Complete data points (no missing value) | 5.4.5 | 176,957 | 84.7 % |
| No outlier by Chauvenet's criterion | 5.4.5, Annex I | 176,939 | 84.7 % |
| In a steady 10-min block (validated data set) | Annex J | 137,312 | 65.8 % |
| Water temperature above 2 degC | 6.3.2 | 137,312 | 65.8 % |
| True wind 0 to 7.9 m/s at reference height | 6.3.2 | 112,500 | 53.9 % |
| Water depth above max(3 sqrt(B T_M), 2.75 V^2/g) | 6.3.2 | 110,855 | 53.1 % |
| Absolute rudder angle below 5 deg | 6.3.2 | 110,855 | 53.1 % |
| Displacement and trim within the tolerance of a reference curve | 4.5, 6.3.2 | 98,048 | 47.0 % |
| Corrected power within the range of that curve | 6.3.2 | 98,044 | 46.9 % |

## Performance indicators

With speed loss as the value, a negative value means the hull and propeller performed worse in the evaluation period than in the reference period.

| Indicator | Event | Value (pp) | 95 % interval | Reference | Evaluation | Notes |
| --- | --- | ---: | --- | --- | --- | --- |
| in service performance | Dry docking | -0.64 | -0.85 to -0.46 | 2023-12-29 to 2024-12-28 (n=47,897) | 2024-12-28 to 2026-01-01 (n=50,147) |  |
| maintenance trigger | window ending 2024-06-26 | -1.18 | -1.44 to -0.95 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-03-28 to 2024-06-26 (n=8,276) |  |
| maintenance trigger | window ending 2024-07-26 | -1.47 | -1.68 to -1.27 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-04-27 to 2024-07-26 (n=12,418) |  |
| maintenance trigger | window ending 2024-08-25 | -1.73 | -1.93 to -1.55 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-05-27 to 2024-08-25 (n=15,939) |  |
| maintenance trigger | window ending 2024-09-24 | -1.88 | -2.11 to -1.65 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-06-26 to 2024-09-24 (n=16,083) |  |
| maintenance trigger | window ending 2024-10-24 | -2.15 | -2.42 to -1.92 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-07-26 to 2024-10-24 (n=15,430) |  |
| maintenance trigger | window ending 2024-11-23 | -2.45 | -2.75 to -2.19 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-08-25 to 2024-11-23 (n=14,181) |  |
| maintenance trigger | window ending 2024-12-23 | -2.55 | -2.89 to -2.29 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-09-24 to 2024-12-23 (n=10,842) |  |
| maintenance trigger | window ending 2025-01-22 | -2.79 | -3.07 to -2.51 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-10-24 to 2025-01-22 (n=10,159) |  |
| maintenance trigger | window ending 2025-02-21 | -2.83 | -3.12 to -2.57 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-11-23 to 2025-02-21 (n=9,845) |  |
| maintenance trigger | window ending 2025-03-23 | -2.90 | -3.22 to -2.53 | 2023-12-29 to 2024-03-28 (n=11,623) | 2024-12-23 to 2025-03-23 (n=9,495) |  |
| maintenance trigger | window ending 2025-04-22 | -1.90 | -2.34 to -1.52 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-01-22 to 2025-04-22 (n=9,601) |  |
| maintenance trigger | window ending 2025-05-22 | -1.18 | -1.51 to -0.80 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-02-21 to 2025-05-22 (n=9,956) |  |
| maintenance trigger | window ending 2025-06-21 | -1.11 | -1.31 to -0.88 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-03-23 to 2025-06-21 (n=13,771) |  |
| maintenance trigger | window ending 2025-07-21 | -1.20 | -1.38 to -1.04 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-04-22 to 2025-07-21 (n=11,977) |  |
| maintenance trigger | window ending 2025-08-20 | -1.49 | -1.69 to -1.29 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-05-22 to 2025-08-20 (n=13,298) |  |
| maintenance trigger | window ending 2025-09-19 | -1.86 | -2.08 to -1.64 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-06-21 to 2025-09-19 (n=12,082) |  |
| maintenance trigger | window ending 2025-10-19 | -2.17 | -2.38 to -1.98 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-07-21 to 2025-10-19 (n=13,634) |  |
| maintenance trigger | window ending 2025-11-18 | -2.55 | -2.81 to -2.37 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-08-20 to 2025-11-18 (n=13,704) |  |
| maintenance trigger | window ending 2025-12-18 | -2.82 | -3.08 to -2.60 | 2023-12-29 to 2024-03-28 (n=11,623) | 2025-09-19 to 2025-12-18 (n=14,323) |  |
| maintenance effect | Hull cleaning and propeller polishing | +2.11 | +1.81 to +2.42 | 2024-12-15 to 2025-03-15 (n=8,807) | 2025-03-16 to 2025-06-14 (n=13,426) |  |

## Indicators by loading condition (outside ISO 19030)

Each indicator formed separately within every reference curve: ballast against ballast, laden against laden. A change in the share of ballast and laden sailing does not move these values. Read them beside the ISO indicators above. A curve is left out (—) when it has fewer than 100 points on 3 days in one period.

| Indicator | Event | ballast (pp, 95 %) | laden (pp, 95 %) |
| --- | --- | --- | --- |
| in service performance | Dry docking | -0.33 (-0.55 to -0.10) | -0.87 (-1.15 to -0.62) |
| maintenance trigger | window ending 2024-06-26 | -1.26 (-1.58 to -0.94) | -1.43 (-1.55 to -1.31) |
| maintenance trigger | window ending 2024-07-26 | -1.41 (-1.68 to -1.16) | -1.65 (-1.79 to -1.50) |
| maintenance trigger | window ending 2024-08-25 | -1.59 (-1.84 to -1.40) | -1.84 (-1.99 to -1.66) |
| maintenance trigger | window ending 2024-09-24 | -1.53 (-1.70 to -1.34) | -2.23 (-2.47 to -2.03) |
| maintenance trigger | window ending 2024-10-24 | -1.68 (-1.83 to -1.51) | -2.60 (-2.82 to -2.39) |
| maintenance trigger | window ending 2024-11-23 | -1.86 (-2.02 to -1.68) | -2.99 (-3.22 to -2.76) |
| maintenance trigger | window ending 2024-12-23 | -2.13 (-2.32 to -1.97) | -3.15 (-3.46 to -2.85) |
| maintenance trigger | window ending 2025-01-22 | -2.51 (-2.73 to -2.32) | -3.57 (-3.87 to -3.27) |
| maintenance trigger | window ending 2025-02-21 | -2.62 (-2.81 to -2.44) | -3.63 (-3.90 to -3.44) |
| maintenance trigger | window ending 2025-03-23 | -2.39 (-2.71 to -1.97) | -3.65 (-3.89 to -3.47) |
| maintenance trigger | window ending 2025-04-22 | -1.20 (-1.73 to -0.73) | -2.57 (-3.04 to -2.12) |
| maintenance trigger | window ending 2025-05-22 | -0.52 (-0.72 to -0.35) | -1.67 (-1.96 to -1.38) |
| maintenance trigger | window ending 2025-06-21 | -0.73 (-0.91 to -0.56) | -1.44 (-1.59 to -1.25) |
| maintenance trigger | window ending 2025-07-21 | -1.14 (-1.38 to -0.94) | -1.48 (-1.69 to -1.29) |
| maintenance trigger | window ending 2025-08-20 | -1.36 (-1.59 to -1.16) | -1.90 (-2.06 to -1.74) |
| maintenance trigger | window ending 2025-09-19 | -1.61 (-1.78 to -1.44) | -2.24 (-2.44 to -2.11) |
| maintenance trigger | window ending 2025-10-19 | -1.83 (-2.03 to -1.67) | -2.41 (-2.60 to -2.26) |
| maintenance trigger | window ending 2025-11-18 | -2.16 (-2.34 to -1.98) | -2.75 (-2.94 to -2.54) |
| maintenance trigger | window ending 2025-12-18 | -2.35 (-2.53 to -2.12) | -3.18 (-3.41 to -2.96) |
| maintenance effect | Hull cleaning and propeller polishing | +2.12 (+1.94 to +2.31) | +2.26 (+2.06 to +2.45) |

## Reference data points by curve and loading condition

| Curve | ballast | laden |
| --- | ---: | ---: |
| ballast | 45,453 | 0 |
| laden | 0 | 52,591 |

## Deviations from ISO 19030-2 to document under ISO 19030-3

- Sampling interval is 300 s; ISO 19030-2 Table 2 asks for 15 s or less (ISO 19030-3, 5.2).

## Sources of ship data

- particulars: synthetic example, not a real ship
- wind: ITTC 7.5-04-01-01.1 (2017) coefficients for a tanker, ballast and laden
- curves: synthetic, for the example only
- data: examples/make_example_data.py (known fouling trend, see README)
