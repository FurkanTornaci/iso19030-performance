"""Formulas of ISO 19030-2: wind (Annexes E, G), validation (Annexes I, J),
reference curves (4.5), performance values (5.4.7, Annex K) and reference conditions (6.3.2)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from conftest import DESIGN_DISP, design_curve

from iso19030 import schema as s
from iso19030.blocks import validate
from iso19030.curves import ReferenceCurves, SpeedPowerCurve
from iso19030.performance import performance_values
from iso19030.reference import ReferenceLimits, minimum_depth, reference_conditions
from iso19030.wind import (
    WindCoefficients,
    air_density,
    relative_wind_from_true,
    true_wind_from_relative,
    wind_at_height,
    wind_resistance_correction,
)

# ------------------------------------------------------------------ wind


def test_head_wind_adds_ship_speed():
    v, psi = relative_wind_from_true(5.0, 0.0, 10.0, 0.0)
    assert v == pytest.approx(15.0)
    assert psi % 360 == pytest.approx(0.0, abs=1e-9)


def test_calm_gives_relative_wind_equal_to_ship_speed():
    v, psi = relative_wind_from_true(0.0, 0.0, 6.0, 123.0)
    assert v == pytest.approx(6.0)
    assert min(psi % 360, 360 - psi % 360) == pytest.approx(0.0, abs=1e-6)


def test_beam_wind_from_starboard():
    # Ship heading north at 10 m/s, true wind 10 m/s from the east: relative wind 45 deg on the starboard bow.
    v, psi = relative_wind_from_true(10.0, 90.0, 10.0, 0.0)
    assert v == pytest.approx(10.0 * np.sqrt(2))
    assert psi == pytest.approx(45.0)


def test_true_relative_round_trip():
    rng = np.random.default_rng(0)
    n = 500
    v_wt, psi_wt = rng.uniform(0.5, 20, n), rng.uniform(0, 360, n)
    v_g, psi_0 = rng.uniform(0, 8, n), rng.uniform(0, 360, n)
    v_wr, psi_wr = relative_wind_from_true(v_wt, psi_wt, v_g, psi_0)
    v_back, psi_back = true_wind_from_relative(v_wr, psi_wr, v_g, psi_0)
    assert np.allclose(v_back, v_wt)
    d = (np.asarray(psi_back) - psi_wt + 180) % 360 - 180
    assert np.allclose(d, 0, atol=1e-8)


def test_wind_profile_one_seventh():
    assert wind_at_height(10.0, 40.0, 10.0) == pytest.approx(10.0 * 0.25 ** (1 / 7))


def test_air_density_standard_atmosphere():
    assert air_density(15.0, 101_325.0) == pytest.approx(1.2250, abs=1e-4)


def test_no_wind_correction_in_calm_water():
    # True wind zero: the relative wind at reference height equals the ship speed from ahead.
    v_g_kn = 12.0
    v_g = v_g_kn * 1852 / 3600
    c = WindCoefficients([0, 180], [0.8, -0.5])
    dp = wind_resistance_correction(9000.0, v_g_kn, v_g, 0.0, 1000.0, 1.225, c(0.0), c(0.0))
    assert dp == pytest.approx(0.0, abs=1e-9)


def test_head_wind_correction_is_positive_and_matches_g2():
    v_g_kn, v_wr, area, rho, cx = 12.0, 20.0, 1000.0, 1.225, 0.8
    v_g = v_g_kn * 1852 / 3600
    dp = wind_resistance_correction(9000.0, v_g_kn, v_wr, 0.0, area, rho, cx, cx, eta_d0=0.7, eta_dm=0.7)
    expected = 0.5 * rho * area * cx * (v_wr**2 - v_g**2) * v_g / 0.7 / 1000.0
    assert dp == pytest.approx(expected)
    assert dp > 0


def test_ittc_table_sign_is_converted():
    c = WindCoefficients.from_ittc("tanker", "ballast", "conventional_bow")
    assert c(0.0) > 0          # head wind is resistance in the ISO convention
    assert c(180.0) < 0
    assert c(350.0) == pytest.approx(c(10.0))


# ------------------------------------------------------------------ validation


def _frame(minutes: int = 30, dt: int = 15, **cols) -> pd.DataFrame:
    n = minutes * 60 // dt
    d = {s.TIMESTAMP: pd.date_range("2024-01-01", periods=n, freq=f"{dt}s", tz="UTC")}
    for k, v in cols.items():
        d[k] = np.full(n, v, float) if np.isscalar(v) else np.asarray(v, float)
    return pd.DataFrame(d)


def test_constant_signal_is_valid_and_has_no_outliers():
    res = validate(_frame(**{s.STW: 12.0, s.RPM: 70.0}), [s.STW, s.RPM])
    assert res.points["valid"].all()
    assert res.outliers_by_parameter.sum() == 0


def test_spike_is_an_outlier():
    rng = np.random.default_rng(3)
    stw = 12.0 + rng.normal(0, 0.05, 120)
    stw[17] = 15.0
    res = validate(_frame(**{s.STW: stw}), [s.STW])
    assert bool(res.points.loc[17, "outlier"])
    assert int(res.points["outlier"].sum()) == 1


def test_headings_around_north_are_screened_like_any_other_heading():
    # Chauvenet's criterion flags the most extreme of ~40 normal samples in about
    # 40 % of blocks, so the test compares north with south rather than expecting none.
    rng = np.random.default_rng(4)
    noise = rng.normal(0, 0.5, 120)
    north = validate(_frame(**{s.HEADING: noise % 360.0}), [s.HEADING])       # values near 0 and near 360
    south = validate(_frame(**{s.HEADING: 180.0 + noise}), [s.HEADING])
    assert north.points["outlier"].tolist() == south.points["outlier"].tolist()
    assert north.points["outlier"].sum() <= 3
    mean = north.blocks[f"{s.HEADING}_mean"]
    assert ((mean + 180) % 360 - 180).abs().max() < 0.5
    assert np.allclose(north.blocks[f"{s.HEADING}_sigma"], south.blocks[f"{s.HEADING}_sigma"])


def test_unsteady_speed_fails_annex_j():
    # Speed ramps 2 kn within the first block: standard error above 0.5 kn.
    stw = np.r_[np.linspace(10, 12, 40), np.full(80, 12.0)]
    res = validate(_frame(**{s.STW: stw}), [s.STW])
    blocks = res.blocks.set_index(s.BLOCK)
    assert not blocks["steady"].iloc[0]
    assert blocks["steady"].iloc[1:].all()


def test_missing_value_invalidates_point_and_short_blocks_fail():
    stw = np.full(120, 12.0)
    stw[5] = np.nan
    res = validate(_frame(**{s.STW: stw}), [s.STW], min_samples=40)
    assert bool(res.points.loc[5, "missing"])
    assert res.blocks["n"].iloc[0] == 39
    assert not res.points.loc[:39, "valid"].any()     # 39 of 40 samples left: block fails min_samples
    assert res.points.loc[40:, "valid"].all()


# ------------------------------------------------------------------ curves and performance values


def test_curve_inverse_and_range():
    c = design_curve()
    for v in (10.0, 12.3, 15.0):
        assert c.speed(c.power(v)) == pytest.approx(v, abs=1e-9)
    assert c.power(12.0) == pytest.approx(np.polyval([200.0, -3500.0, 19000.0], 12.0))
    assert np.isnan(c.power(9.0))
    assert np.isnan(c.speed(c.p_max * 1.1))


def test_curve_selection_tolerances():
    a = SpeedPowerCurve("a", [10, 12, 15], [4000, 6500, 12000], 100_000, trim=2.0)
    b = SpeedPowerCurve("b", [10, 12, 15], [4000, 6500, 12000], 200_000, trim=0.0)
    rc = ReferenceCurves([a, b], lpp=300.0)
    idx = rc.select([103_000, 196_000, 160_000, 100_000], [2.3, 0.0, 0.0, 3.0])
    assert list(idx) == [0, 1, -1, -1]       # last one: trim 1.0 m off, tolerance 0.6 m
    rc2 = ReferenceCurves([a, b], lpp=300.0, trim_tolerance=None)
    assert list(rc2.select([100_000], [3.0])) == [0]


@pytest.mark.parametrize("ratio", [1.0, 1.03, 0.97])
def test_speed_loss_and_power_increase_are_recovered(ratio):
    c = design_curve()
    rc = ReferenceCurves([c], lpp=290.0)
    p = 9000.0
    disp = DESIGN_DISP * ratio
    v_e = float(c.speed(p)) * (1 / ratio) ** (2 / 9)
    v_m = 0.95 * v_e
    df = pd.DataFrame({s.DISPLACEMENT: [disp], s.TRIM: [0.0], s.STW: [v_m], "corrected_power": [p]})
    out = performance_values(df, rc)
    assert out["speed_loss"].iloc[0] == pytest.approx(-5.0, abs=1e-6)
    p_e = float(c.power(v_m)) * ratio ** (2 / 3)
    assert out["power_increase"].iloc[0] == pytest.approx(100 * (p - p_e) / p_e, abs=1e-6)
    assert out["power_increase"].iloc[0] > 0


# ------------------------------------------------------------------ reference conditions


def test_minimum_depth():
    assert minimum_depth(45.0, 16.0, 10.0) == pytest.approx(3 * np.sqrt(45 * 16))
    v = 30.0 * 1852 / 3600
    assert minimum_depth(10.0, 2.0, 30.0) == pytest.approx(2.75 * v**2 / 9.80665)


def test_reference_conditions_funnel():
    n = 6
    df = pd.DataFrame({
        s.WATER_TEMP: [15, 1, 15, 15, 15, np.nan],
        s.TRUE_WIND_SPEED: [3, 3, 9, 3, 3, 3],
        s.WATER_DEPTH: [3000, 3000, 3000, 40, 3000, 3000],
        s.DRAUGHT_MEAN: [16.0] * n,
        s.STW: [12.0] * n,
        s.RUDDER: [0.0] * n,
        s.SOG: [12.0] * n,
        "curve": ["design"] * n,
        "power_in_curve_range": [True] * n,
    })
    mask, funnel = reference_conditions(df, 45.0)
    assert list(mask) == [True, False, False, False, True, False]
    assert funnel["remaining"].tolist()[:4] == [6, 4, 3, 2]
    mask2, _ = reference_conditions(df, 45.0, ReferenceLimits(missing_water_temperature="pass"))
    assert list(mask2) == [True, False, False, False, True, True]


def test_wave_limits_are_optional_and_drop_rough_or_missing_points():
    n = 4
    df = pd.DataFrame({
        s.WATER_TEMP: [15.0] * n, s.TRUE_WIND_SPEED: [3.0] * n, s.WATER_DEPTH: [3000.0] * n,
        s.DRAUGHT_MEAN: [16.0] * n, s.STW: [12.0] * n, s.RUDDER: [0.0] * n, s.SOG: [12.0] * n,
        "curve": ["design"] * n, "power_in_curve_range": [True] * n,
        s.WAVE_HEIGHT: [1.0, 2.5, 1.8, np.nan], s.SWELL_HEIGHT: [0.5, 2.0, 1.6, np.nan],
    })
    assert reference_conditions(df, 45.0)[0].all()                        # ISO: no wave condition
    mask, funnel = reference_conditions(df, 45.0, ReferenceLimits(max_wave_height_m=2.0))
    assert list(mask) == [True, False, True, False]
    assert "not in ISO 19030" in funnel["step"].iloc[-1]
    mask, _ = reference_conditions(df, 45.0, ReferenceLimits(max_wave_height_m=2.0, max_swell_height_m=1.5))
    assert list(mask) == [True, False, False, False]
