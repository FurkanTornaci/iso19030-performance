"""Reference conditions, ISO 19030-2 clause 6.3.2.

A data point is used for an indicator only when all of the following hold:

* water temperature above 2 degC and no other sign of trading in ice;
* true wind speed between 0 and 7.9 m/s (Beaufort 0 to 4);
* water depth above max(3 sqrt(B T_M), 2.75 V^2 / g);
* absolute rudder angle below 5 deg;
* displacement within 5 % (and trim within 0.2 % of LPP, 4.5) of a reference curve;
* corrected delivered power within the power range of that curve.

Two optional limits on significant wave height (total, or swell only) can be
added after these. They are not part of ISO 19030, which filters on wind alone,
and are meant for a sensitivity run beside the ISO result.

The conditions are applied in this order and the count left after each one is
returned as a funnel, so the cause of every exclusion can be traced.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import schema as s
from .constants import G, KNOT, MAX_RUDDER_ANGLE_DEG, MAX_TRUE_WIND_SPEED_MS, MIN_WATER_TEMPERATURE_C


@dataclass
class ReferenceLimits:
    min_water_temperature: float = MIN_WATER_TEMPERATURE_C
    max_true_wind_speed: float = MAX_TRUE_WIND_SPEED_MS
    max_rudder_angle: float = MAX_RUDDER_ANGLE_DEG
    # What to do where depth or water temperature is missing. "fail" excludes
    # the point; "pass" keeps it, as NOTE 1 of 6.3.2 allows when the depth is
    # beyond the echo sounder's range.
    missing_depth: str = "fail"
    missing_water_temperature: str = "fail"
    # Not part of ISO 19030. Off unless set, for example 1.0 kn to screen
    # out strong currents.
    max_sog_stw_difference_kn: float | None = None
    # Not part of ISO 19030. Off unless set: significant wave height (wind waves
    # and swell) and swell height limits in m, for a wave-filter sensitivity.
    # Points without a wave value fail.
    max_wave_height_m: float | None = None
    max_swell_height_m: float | None = None

    @property
    def wave_limited(self) -> bool:
        return self.max_wave_height_m is not None or self.max_swell_height_m is not None


def minimum_depth(breadth: float, mean_draught, stw_kn) -> np.ndarray:
    """Formulae (5) and (6); the ship speed is taken as speed through water."""
    v = np.asarray(stw_kn, float) * KNOT
    return np.maximum(3.0 * np.sqrt(breadth * np.asarray(mean_draught, float)), 2.75 * v**2 / G)


def reference_conditions(df: pd.DataFrame, breadth: float, limits: ReferenceLimits | None = None) -> tuple[pd.Series, pd.DataFrame]:
    limits = limits or ReferenceLimits()
    mask = pd.Series(True, index=df.index)
    rows = [("Corrected data set", "5.4.6", len(df), 0)]

    def step(label: str, clause: str, condition) -> None:
        nonlocal mask
        cond = pd.Series(condition, index=df.index).fillna(False).astype(bool)
        before = int(mask.sum())
        mask &= cond
        rows.append((label, clause, int(mask.sum()), before - int(mask.sum())))

    temp = df.get(s.WATER_TEMP, pd.Series(np.nan, index=df.index))
    step(f"Water temperature above {limits.min_water_temperature:g} degC", "6.3.2",
         (temp > limits.min_water_temperature) | (temp.isna() & (limits.missing_water_temperature == "pass")))
    if s.IN_ICE in df:
        step("No indication of trading in ice", "6.3.2", ~df[s.IN_ICE].fillna(False).astype(bool))

    wind = df["true_wind_speed_ref"] if "true_wind_speed_ref" in df else df[s.TRUE_WIND_SPEED]
    step(f"True wind 0 to {limits.max_true_wind_speed:g} m/s at reference height", "6.3.2",
         (wind >= 0) & (wind <= limits.max_true_wind_speed))

    depth = df.get(s.WATER_DEPTH, pd.Series(np.nan, index=df.index))
    need = minimum_depth(breadth, df[s.DRAUGHT_MEAN], df[s.STW])
    step("Water depth above max(3 sqrt(B T_M), 2.75 V^2/g)", "6.3.2",
         (depth > need) | (depth.isna() & (limits.missing_depth == "pass")))

    if s.RUDDER in df and df[s.RUDDER].notna().any():
        step(f"Absolute rudder angle below {limits.max_rudder_angle:g} deg", "6.3.2",
             df[s.RUDDER].abs() < limits.max_rudder_angle)

    step("Displacement and trim within the tolerance of a reference curve", "4.5, 6.3.2", df["curve"].notna())
    step("Corrected power within the range of that curve", "6.3.2", df["power_in_curve_range"])

    if limits.max_sog_stw_difference_kn is not None:
        step(f"|SOG - STW| below {limits.max_sog_stw_difference_kn:g} kn (not in ISO 19030)", "none",
             (df[s.SOG] - df[s.STW]).abs() < limits.max_sog_stw_difference_kn)

    if limits.max_wave_height_m is not None:
        step(f"Significant wave height at most {limits.max_wave_height_m:g} m (not in ISO 19030)", "none",
             df.get(s.WAVE_HEIGHT, pd.Series(np.nan, index=df.index)) <= limits.max_wave_height_m)
    if limits.max_swell_height_m is not None:
        step(f"Swell height at most {limits.max_swell_height_m:g} m (not in ISO 19030)", "none",
             df.get(s.SWELL_HEIGHT, pd.Series(np.nan, index=df.index)) <= limits.max_swell_height_m)

    funnel = pd.DataFrame(rows, columns=["step", "clause", "remaining", "removed"])
    return mask, funnel
