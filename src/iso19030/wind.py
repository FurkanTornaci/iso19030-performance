"""Wind: true and relative wind (ISO 19030-2 Annex E) and the wind resistance
correction of delivered power (Annex G).

Conventions follow the standard. Relative wind direction is 0 deg for head
wind and 90 deg for wind on the starboard beam. True wind direction is the
direction the wind comes from, in degrees from true north. Wind speeds are in
m/s, ship speeds in knots at the interface and m/s inside the formulae.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Protocol

import numpy as np
import pandas as pd

from .constants import (
    DEFAULT_AIR_PRESSURE_PA,
    DEFAULT_AIR_TEMPERATURE_C,
    DEFAULT_WIND_REFERENCE_HEIGHT_M,
    KNOT,
    R_AIR,
    WIND_PROFILE_EXPONENT,
)


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=float)


def true_wind_from_relative(v_wr, psi_wr, v_g, psi_0) -> tuple[np.ndarray, np.ndarray]:
    """True wind speed and direction at anemometer height, Formulae (E.1) and (E.2).

    v_wr: relative wind speed (m/s); psi_wr: relative wind direction (deg);
    v_g: speed over ground (m/s); psi_0: heading (deg).
    """
    v_wr, psi_wr, v_g, psi_0 = map(_f, (v_wr, psi_wr, v_g, psi_0))
    a = np.radians(psi_wr + psi_0)
    h = np.radians(psi_0)
    num = v_wr * np.sin(a) - v_g * np.sin(h)
    den = v_wr * np.cos(a) - v_g * np.cos(h)
    # hypot(num, den) equals Formula (E.1); atan2 reproduces the +180 deg branch of (E.2).
    return np.hypot(num, den), np.degrees(np.arctan2(num, den)) % 360.0


def relative_wind_from_true(v_wt, psi_wt, v_g, psi_0) -> tuple[np.ndarray, np.ndarray]:
    """Relative wind speed and direction from true wind, Formulae (E.4) and (E.5)."""
    v_wt, psi_wt, v_g, psi_0 = map(_f, (v_wt, psi_wt, v_g, psi_0))
    d = np.radians(psi_wt - psi_0)
    x = v_g + v_wt * np.cos(d)
    y = v_wt * np.sin(d)
    return np.hypot(x, y), np.degrees(np.arctan2(y, x)) % 360.0


def wind_at_height(v, z_from, z_to) -> np.ndarray:
    """Wind speed moved between heights with the 1/7 power profile, Formula (E.3)."""
    v, z_from, z_to = map(_f, (v, z_from, z_to))
    with np.errstate(divide="ignore", invalid="ignore"):
        out = v * (z_to / z_from) ** WIND_PROFILE_EXPONENT
    return np.where((z_from > 0) & (z_to > 0), out, np.nan)


def air_density(temperature_c=DEFAULT_AIR_TEMPERATURE_C, pressure_pa=DEFAULT_AIR_PRESSURE_PA) -> np.ndarray:
    """Air density from air temperature and pressure, Formula (G.5)."""
    return _f(pressure_pa) / (R_AIR * (_f(temperature_c) + 273.15))


@dataclass(frozen=True)
class WindGeometry:
    """Windage data for one reference condition, normally the design condition (4.5).

    transverse_area: transverse projected area above the waterline at the
        design draught, A_ref (m2).
    anemometer_height: anemometer height above the waterline at the design
        draught, Z_a,ref (m).
    reference_height: height the wind coefficients refer to above the
        waterline at the design draught, Z_ref,ref (m). The standard uses 10 m
        when the wind-tunnel reference height is not known.
    """

    transverse_area: float
    breadth: float
    design_draught: float
    anemometer_height: float
    reference_height: float = DEFAULT_WIND_REFERENCE_HEIGHT_M

    def at_draught(self, draught) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Area A, anemometer height Z_a and reference height Z_ref at the current
        draught, Formulae (E.6) to (E.9), (G.3) and (G.4). Trim is neglected."""
        dt = self.design_draught - _f(draught)
        area = self.transverse_area + dt * self.breadth
        z_a = self.anemometer_height + dt
        with np.errstate(divide="ignore", invalid="ignore"):
            z_ref = (self.transverse_area * (self.reference_height + dt) + 0.5 * self.breadth * dt**2) / area
        return area, z_a, z_ref


class Coefficients(Protocol):
    def __call__(self, psi_deg, draught=None) -> np.ndarray: ...


def _fold(psi) -> np.ndarray:
    """Fold a direction onto 0-180 deg; the coefficients are taken as symmetric."""
    p = np.mod(_f(psi), 360.0)
    return np.where(p > 180.0, 360.0 - p, p)


class WindCoefficients:
    """Wind resistance coefficient C(psi) on the transverse projected area.

    Values are stored in the ISO 19030 sign convention: positive means
    resistance, so head wind gives a positive coefficient. Tables in the ITTC
    convention, where head wind is negative, are read with ``convention="ittc"``
    and change sign on loading. Coefficients between table angles are linearly
    interpolated.
    """

    def __init__(self, angles_deg, coefficients, convention: str = "iso", label: str = ""):
        if convention not in {"iso", "ittc"}:
            raise ValueError("convention must be 'iso' or 'ittc'")
        a = _f(angles_deg)
        c = _f(coefficients) * (-1.0 if convention == "ittc" else 1.0)
        order = np.argsort(a)
        self.angles = a[order]
        self.values = c[order]
        if self.angles[0] > 0 or self.angles[-1] < 180:
            raise ValueError("wind coefficients must cover 0 to 180 deg")
        self.label = label

    def __call__(self, psi_deg, draught=None) -> np.ndarray:
        return np.interp(_fold(psi_deg), self.angles, self.values)

    @classmethod
    def from_csv(cls, path: str | Path, convention: str = "iso") -> "WindCoefficients":
        """CSV with columns ``angle_deg`` and ``coefficient``."""
        t = pd.read_csv(path)
        return cls(t["angle_deg"], t["coefficient"], convention, label=str(path))

    @classmethod
    def from_ittc(cls, ship_type: str, loading_condition: str, other_details: str) -> "WindCoefficients":
        """Vessel-type coefficients from the ITTC 2017 table bundled with the package
        (ITTC 7.5-04-01-01.1), as Annex G allows when no wind-tunnel data exist."""
        t = ittc_table()
        sel = t[(t.ship_type == ship_type) & (t.loading_condition == loading_condition) & (t.other_details == other_details)]
        if sel.empty:
            options = t[["ship_type", "loading_condition", "other_details"]].drop_duplicates().to_string(index=False)
            raise KeyError(f"no ITTC coefficients for {ship_type}/{loading_condition}/{other_details}; options:\n{options}")
        return cls(sel.angle_of_attack, sel.wind_resistance_coefficient, "ittc",
                   label=f"ITTC 2017 {ship_type} {loading_condition} {other_details}")


class DraughtInterpolatedCoefficients:
    """Two coefficient sets at two draughts, linearly interpolated in draught and
    held constant outside them (for example ITTC ballast and laden sets)."""

    def __init__(self, low_draught: float, low: WindCoefficients, high_draught: float, high: WindCoefficients):
        if high_draught <= low_draught:
            raise ValueError("high_draught must exceed low_draught")
        self.low_draught, self.low, self.high_draught, self.high = low_draught, low, high_draught, high
        self.label = f"{low.label} at {low_draught} m to {high.label} at {high_draught} m"

    def __call__(self, psi_deg, draught=None) -> np.ndarray:
        if draught is None:
            raise ValueError("draught is needed for draught-dependent coefficients")
        w = np.clip((_f(draught) - self.low_draught) / (self.high_draught - self.low_draught), 0.0, 1.0)
        return (1.0 - w) * self.low(psi_deg) + w * self.high(psi_deg)


def ittc_table() -> pd.DataFrame:
    """The ITTC 2017 wind coefficient table shipped with the package (ITTC sign convention)."""
    with resources.files("iso19030").joinpath("data/ittc_wind_coefficients_2017.csv").open("r") as handle:
        return pd.read_csv(handle)


def wind_resistance_correction(
    delivered_power_kw,
    sog_kn,
    v_wr_ref,
    psi_wr_ref,
    area,
    rho_air,
    c_rw,
    c_0w,
    eta_d0: float = 0.7,
    eta_dm: float = 0.7,
) -> np.ndarray:
    """Wind resistance correction Delta P_W in kW, Formula (G.2).

    The corrected delivered power is P_D - Delta P_W (Formula G.1). A positive
    correction means the wind added resistance.
    """
    v_g = _f(sog_kn) * KNOT
    r_rw = 0.5 * _f(rho_air) * _f(v_wr_ref) ** 2 * _f(area) * _f(c_rw)
    r_0w = 0.5 * _f(rho_air) * v_g**2 * _f(area) * _f(c_0w)
    p_d_w = _f(delivered_power_kw) * 1000.0
    return ((r_rw - r_0w) * v_g / eta_d0 + p_d_w * (1.0 - eta_dm / eta_d0)) / 1000.0


def apply_wind_correction(
    df: pd.DataFrame,
    geometry: WindGeometry,
    coefficients: Coefficients,
    eta_d0: float = 0.7,
    eta_dm: float = 0.7,
) -> pd.DataFrame:
    """Add wind at reference height and the corrected delivered power to a table.

    Needs true wind speed and direction at anemometer height, speed over
    ground, heading, mean draught and delivered power. Air temperature and
    pressure are used where present and fall back to the Table 1 defaults.
    """
    from . import schema as s

    out = df.copy()
    tm = out[s.DRAUGHT_MEAN].to_numpy(float)
    area, z_a, z_ref = geometry.at_draught(tm)
    v_wt_ref = wind_at_height(out[s.TRUE_WIND_SPEED], z_a, z_ref)
    v_g = out[s.SOG].to_numpy(float) * KNOT
    v_wr_ref, psi_wr_ref = relative_wind_from_true(v_wt_ref, out[s.TRUE_WIND_DIR], v_g, out[s.HEADING])
    t_air = out[s.AIR_TEMP].fillna(DEFAULT_AIR_TEMPERATURE_C) if s.AIR_TEMP in out else DEFAULT_AIR_TEMPERATURE_C
    p_air = out[s.AIR_PRESSURE].fillna(DEFAULT_AIR_PRESSURE_PA) if s.AIR_PRESSURE in out else DEFAULT_AIR_PRESSURE_PA
    rho = air_density(t_air, p_air) * np.ones(len(out))
    c_rw = coefficients(psi_wr_ref, tm)
    c_0w = coefficients(np.zeros(len(out)), tm)
    dp = wind_resistance_correction(out[s.POWER], out[s.SOG], v_wr_ref, psi_wr_ref, area, rho, c_rw, c_0w, eta_d0, eta_dm)
    out["transverse_area"] = area
    out["anemometer_height"] = z_a
    out["true_wind_speed_ref"] = v_wt_ref
    out["relative_wind_speed_ref"] = v_wr_ref
    out["relative_wind_direction_ref"] = psi_wr_ref
    out["air_density"] = rho
    out["wind_resistance_coefficient"] = c_rw
    out["wind_correction"] = dp
    out["corrected_power"] = out[s.POWER].to_numpy(float) - dp
    return out
