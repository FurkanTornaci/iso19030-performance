"""Reading the ship data file, the vessel files, and the whole processing flow on synthetic voyages."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from conftest import synthetic_voyage

from iso19030 import schema as s
from iso19030.config import Vessel
from iso19030.io import load_data, read_data_file
from iso19030.pipeline import Options, Pipeline
from iso19030.reference import ReferenceLimits

ROOT = Path(__file__).resolve().parents[1]


def _as_file(df: pd.DataFrame) -> pd.DataFrame:
    """A table as it is written in a data file: ISO times and air pressure in hPa."""
    out = df.copy()
    out[s.TIMESTAMP] = out[s.TIMESTAMP].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out[s.AIR_PRESSURE] = out[s.AIR_PRESSURE] / 100.0
    return out


def test_data_file_is_read_in_package_units(tmp_path):
    f = tmp_path / "ship.csv"
    raw = synthetic_voyage(hours=1)
    raw[s.LOADING_CONDITION] = " Laden "
    _as_file(raw).to_csv(f, index=False)
    d = read_data_file(f)
    assert d[s.TIMESTAMP].iloc[0] == pd.Timestamp("2024-02-01", tz="UTC")
    assert d[s.AIR_PRESSURE].iloc[0] == pytest.approx(101_325.0)          # hPa in the file, Pa inside
    assert (d[s.LOADING_CONDITION] == "laden").all()


def test_air_pressure_in_pa_is_refused(tmp_path):
    f = tmp_path / "ship.csv"
    bad = _as_file(synthetic_voyage(hours=1))
    bad[s.AIR_PRESSURE] *= 100.0
    bad.to_csv(f, index=False)
    with pytest.raises(ValueError, match="hPa"):
        read_data_file(f)


def test_day_first_stamps_and_overlapping_files(tmp_path):
    rows = "timestamp,speed_through_water\n17/03/2026 08:57,12.0\n17/03/2026 08:57,12.0\n17/03/2026 08:58,12.1\n"
    (tmp_path / "a.csv").write_text(rows)
    (tmp_path / "b.csv").write_text(rows)                                  # the same rows again
    d = load_data(tmp_path)
    assert d[s.TIMESTAMP].iloc[0] == pd.Timestamp("2026-03-17 08:57", tz="UTC")
    assert len(d) == 2                                                     # exact duplicates dropped


def test_template_and_example_vessel_files_load():
    for p in ("templates/vessel_template.yaml", "vessels/example_tanker.yaml"):
        v = Vessel.from_yaml(ROOT / p)
        assert len(v.curves) >= 2
        assert v.wind_geometry.transverse_area > 0


def _run(vessel, raw, **kw):
    return Pipeline(vessel, Options(bootstrap=0, **kw)).run(raw)


def test_known_speed_loss_is_recovered_in_calm_water(vessel):
    raw = synthetic_voyage(hours=12, speed_loss_pct=-5.0)
    r = _run(vessel, raw)
    assert len(r.reference) > 0.9 * len(raw)
    assert r.reference["speed_loss"].mean() == pytest.approx(-5.0, abs=0.1)
    assert r.reference["wind_correction"].abs().max() < 5.0              # kW; calm water, SOG and heading noise only
    remaining = r.funnel["remaining"].tolist()
    assert remaining == sorted(remaining, reverse=True)
    assert r.info["wind_source"].startswith("relative wind")
    assert r.info["air_source"] == "data file"


def test_head_wind_is_corrected(vessel):
    calm = _run(vessel, synthetic_voyage(hours=6, true_wind_ms=0.0))
    windy = _run(vessel, synthetic_voyage(hours=6, true_wind_ms=6.0))
    # The ship heads 045 deg and the wind comes from 000 deg: Annex E recovers 6 m/s at the anemometer.
    assert windy.prepared[s.TRUE_WIND_SPEED].median() == pytest.approx(6.0, abs=0.05)
    assert windy.prepared["wind_correction"].median() > 0
    # Same measured power and speed: the corrected power is lower, so the ship looks better than in calm water.
    assert windy.reference["speed_loss"].mean() > calm.reference["speed_loss"].mean()


def test_strong_wind_and_shallow_water_are_excluded(vessel):
    raw = synthetic_voyage(hours=6, true_wind_ms=12.0)
    raw.loc[raw.index[: len(raw) // 2], s.WATER_DEPTH] = 30.0
    r = _run(vessel, raw)
    assert len(r.reference) == 0
    steps = r.funnel.set_index("step")["remaining"]
    assert any("True wind" in k for k in steps.index)


def test_block_data_points_and_saved_outputs(vessel, tmp_path):
    raw = synthetic_voyage(hours=6)
    r = _run(vessel, raw, data_points="blocks")
    assert len(r.prepared) == 36                          # 6 h of 10-min blocks
    assert r.reference["speed_loss"].mean() == pytest.approx(-5.0, abs=0.1)
    out = r.save(tmp_path / "out")
    for name in ("report.md", "report.html", "funnel.csv", "indicators.csv", "daily_values.csv",
                 "prepared.parquet", "reference.parquet", "run.json", "figures/data_funnel.png",
                 "figures/speed_loss.png"):
        assert (out / name).exists(), name
    text = (out / "report.md").read_text()
    assert "Data funnel" in text and "Deviations" in text
    assert "data:image/png;base64," in (out / "report.html").read_text()


def test_missing_required_column_is_named(vessel):
    raw = synthetic_voyage(hours=1).drop(columns=[s.HEADING])
    with pytest.raises(ValueError, match="heading"):
        _run(vessel, raw)


def test_missing_displacement_is_named(vessel):
    raw = synthetic_voyage(hours=1).drop(columns=[s.DISPLACEMENT])
    with pytest.raises(ValueError, match="displacement"):
        _run(vessel, raw)


def test_power_from_torque_and_rpm(vessel):
    raw = synthetic_voyage(hours=3)
    raw[s.TORQUE] = raw[s.POWER] * 60 / (2 * np.pi * raw[s.RPM])
    r = _run(vessel, raw.drop(columns=[s.POWER]))
    assert r.info["power_source"].startswith("shaft torque")
    assert r.reference["speed_loss"].mean() == pytest.approx(-5.0, abs=0.1)


def test_draughts_in_centimetres_are_caught(vessel):
    raw = synthetic_voyage(hours=2)
    raw[[s.DRAUGHT_FWD, s.DRAUGHT_AFT]] *= 100
    with pytest.raises(ValueError, match="centimetres"):
        _run(vessel, raw)


def test_true_wind_from_another_source_is_a_deviation(vessel):
    raw = synthetic_voyage(hours=3).drop(columns=[s.REL_WIND_SPEED, s.REL_WIND_DIR])
    raw[s.TRUE_WIND_SPEED] = 0.0
    raw[s.TRUE_WIND_DIR] = 0.0
    r = _run(vessel, raw)
    assert any("True wind is taken from the data file" in d for d in r.deviations)
    assert np.isfinite(r.reference["speed_loss"]).all()


def test_missing_environment_columns_use_iso_defaults(vessel):
    raw = synthetic_voyage(hours=3).drop(columns=[s.AIR_TEMP, s.AIR_PRESSURE, s.WATER_DEPTH, s.WATER_TEMP])
    r = _run(vessel, raw)
    assert r.info["air_source"].startswith("constants of ISO 19030-2 Table 1")
    assert len(r.reference) > 0.9 * len(raw)
    assert any("No water depth" in d for d in r.deviations)
    assert any("No water temperature" in d for d in r.deviations)


def test_wave_limit_uses_the_data_file_and_is_a_deviation(vessel):
    raw = synthetic_voyage(hours=6)
    iso = _run(vessel, raw)
    raw[s.WAVE_HEIGHT] = np.where(np.arange(len(raw)) % 2 == 0, 1.0, 3.0)      # every second point is rough
    r = _run(vessel, raw, limits=ReferenceLimits(max_wave_height_m=2.0))
    assert len(r.reference) == int((iso.reference.index % 2 == 0).sum())       # the calm half is kept
    assert "wave" in r.funnel["step"].iloc[-1]
    assert any("no wave criterion" in d for d in r.deviations)
    with pytest.raises(ValueError, match="swell_wave_height"):
        _run(vessel, raw, limits=ReferenceLimits(max_swell_height_m=2.0))


def test_loading_condition_is_counted_by_curve(vessel):
    raw = synthetic_voyage(hours=3)
    raw[s.LOADING_CONDITION] = "laden"
    r = _run(vessel, raw)
    assert r.info["curve_by_condition"] == {"design": {"laden": len(r.reference)}}
