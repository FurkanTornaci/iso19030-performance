"""Synthetic ship and data for the tests. Nothing here comes from a real ship."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from iso19030 import schema as s
from iso19030.config import Event, Vessel
from iso19030.constants import KNOT
from iso19030.curves import ReferenceCurves, SpeedPowerCurve
from iso19030.wind import WindCoefficients, WindGeometry, relative_wind_from_true

DESIGN_DISP = 200_000.0
BALLAST_DISP = 100_000.0


def design_curve() -> SpeedPowerCurve:
    return SpeedPowerCurve.from_polynomial("design", [200.0, -3500.0, 19000.0], (10.0, 15.0), DESIGN_DISP, 0.0, 16.0)


def ballast_curve() -> SpeedPowerCurve:
    return SpeedPowerCurve.from_polynomial("ballast", [180.0, -3200.0, 17000.0], (10.0, 15.0), BALLAST_DISP, 2.0, 8.0)


@pytest.fixture
def vessel() -> Vessel:
    curves = ReferenceCurves([ballast_curve(), design_curve()], lpp=290.0)
    return Vessel(
        name="Synthetic", lpp=290.0, breadth=45.0, design_draught=16.0,
        wind_geometry=WindGeometry(1000.0, 45.0, 16.0, 30.0),
        wind_coefficients=WindCoefficients([0, 90, 180], [0.8, 0.0, -0.5]),
        curves=curves,
        events=[Event("dry_dock", pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2024-01-10", tz="UTC"), "DD")],
    )


def synthetic_voyage(hours: float = 24.0, dt_s: float = 15.0, speed_loss_pct: float = -5.0, power_kw: float = 9000.0,
                     true_wind_ms: float = 0.0, start: str = "2024-02-01", seed: int = 1) -> pd.DataFrame:
    """Steady passage at constant power on the design curve with a known speed loss.

    Wind is logged as relative wind, so the pipeline derives true wind by Annex E.
    """
    rng = np.random.default_rng(seed)
    n = int(hours * 3600 / dt_s)
    t = pd.date_range(start, periods=n, freq=f"{dt_s:g}s", tz="UTC")
    v_e = float(design_curve().speed(power_kw))
    v_m = v_e * (1.0 + speed_loss_pct / 100.0)
    heading = 45.0
    sog = np.full(n, v_m)
    # True wind from the north at true_wind_ms; relative wind seen by a ship heading 045 deg.
    v_wr, psi_wr = relative_wind_from_true(np.full(n, true_wind_ms), np.zeros(n), sog * KNOT, np.full(n, heading))
    run = np.cumsum(np.full(n, v_m * KNOT * dt_s)) / 111_000.0
    return pd.DataFrame({
        s.TIMESTAMP: t,
        s.STW: v_m + rng.normal(0, 0.02, n),
        s.SOG: sog + rng.normal(0, 0.02, n),
        s.POWER: power_kw + rng.normal(0, 20.0, n),
        s.RPM: 70.0 + rng.normal(0, 0.2, n),
        s.HEADING: (heading + rng.normal(0, 0.3, n)) % 360.0,
        s.RUDDER: rng.normal(0, 0.3, n),
        s.REL_WIND_SPEED: v_wr,
        s.REL_WIND_DIR: psi_wr,
        s.DRAUGHT_FWD: np.full(n, 16.0),
        s.DRAUGHT_AFT: np.full(n, 16.0),
        s.DISPLACEMENT: np.full(n, DESIGN_DISP),
        s.LAT: 50.0 + run * np.cos(np.radians(heading)),
        s.LON: -20.0 + run * np.sin(np.radians(heading)),
        s.WATER_DEPTH: np.full(n, 3000.0),
        s.WATER_TEMP: np.full(n, 15.0),
        s.AIR_TEMP: np.full(n, 15.0),
        s.AIR_PRESSURE: np.full(n, 101_325.0),
    })

