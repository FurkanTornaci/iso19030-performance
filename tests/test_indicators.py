"""Performance indicators, ISO 19030-2 6.3.3 and Formulas (7) to (9), on series with known answers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from iso19030.config import Event
from iso19030.indicators import (
    compute_indicators,
    dry_docking_performance,
    in_service_performance,
    maintenance_effect,
    maintenance_trigger,
)

UTC = "UTC"


def ts(x: str) -> pd.Timestamp:
    return pd.Timestamp(x, tz=UTC)


def hourly(start: str, end: str, value) -> pd.Series:
    idx = pd.date_range(start, end, freq="h", tz=UTC, inclusive="left")
    v = value(np.arange(len(idx))) if callable(value) else np.full(len(idx), float(value))
    return pd.Series(v, index=idx)


def test_maintenance_effect_is_after_minus_before():
    pv = pd.concat([hourly("2024-01-01", "2024-05-01", -3.0), hourly("2024-05-02", "2024-09-01", -1.0)])
    e = Event("hull_clean", ts("2024-05-01"), ts("2024-05-01"), "clean")
    r = maintenance_effect(pv, e, ts("2024-01-01"), ts("2024-09-01"))
    assert r.value_pp == pytest.approx(2.0)
    assert r.ref_start == ts("2024-02-01") and r.ref_end == ts("2024-05-01")
    assert r.eval_start == ts("2024-05-02") and r.eval_end == ts("2024-07-31")
    assert r.notes == []


def test_maintenance_effect_periods_are_cut_at_neighbouring_events():
    pv = hourly("2024-01-01", "2024-09-01", -2.0)
    e = Event("hull_clean", ts("2024-03-01"), ts("2024-03-01"))
    r = maintenance_effect(pv, e, ts("2024-02-01"), ts("2024-04-01"))
    assert r.ref_start == ts("2024-02-01")
    assert r.eval_end == ts("2024-04-01")
    assert any("shorter than 90" in n for n in r.notes)
    assert any("cut at the previous event" in n for n in r.notes)


def test_in_service_performance_first_year_against_rest():
    dd = Event("dry_dock", ts("2023-01-01"), ts("2023-01-10"))
    pv = pd.concat([hourly("2023-01-11", "2024-01-11", -1.0), hourly("2024-01-11", "2025-01-11", -4.0)])
    r = in_service_performance(pv, dd, ts("2025-01-11"))
    assert r.value_pp == pytest.approx(-3.0)
    assert r.ref_start == ts("2023-01-11")
    assert r.notes == []


def test_dry_docking_performance_averages_earlier_periods_equally():
    # Formula (7): each reference period weighs the same, however many points it holds.
    docks = [Event("dry_dock", ts("2018-01-01"), ts("2018-01-10")),
             Event("dry_dock", ts("2020-01-01"), ts("2020-01-10")),
             Event("dry_dock", ts("2022-01-01"), ts("2022-01-10"))]
    pv = pd.concat([
        hourly("2018-01-11", "2019-01-11", -1.0),
        hourly("2020-01-11", "2020-03-11", -3.0),           # few points
        hourly("2022-01-11", "2023-01-11", 0.0),
    ])
    r = dry_docking_performance(pv, docks, ts("2023-01-11"))
    assert r.reference_mean == pytest.approx(-2.0)
    assert r.value_pp == pytest.approx(2.0)


def test_dry_docking_needs_two_dockings():
    assert dry_docking_performance(hourly("2024-01-01", "2024-02-01", 0.0),
                                   [Event("dry_dock", ts("2023-01-01"), ts("2023-01-02"))], ts("2024-02-01")) is None


def test_maintenance_trigger_follows_a_linear_decline():
    dd = Event("dry_dock", ts("2024-01-01"), ts("2024-01-01"))
    start = ts("2024-01-02")
    pv = hourly("2024-01-02", "2025-01-02", lambda i: -0.01 * i / 24.0)   # -0.01 pp a day
    r = maintenance_trigger(pv, dd, [ts("2024-10-01")])[0]
    # Reference: the first 90 days; evaluation: the 90 days before 1 October.
    ref_mid = 45.0
    eval_mid = (ts("2024-10-01") - start).days - 45.0
    assert r.value_pp == pytest.approx(-0.01 * (eval_mid - ref_mid), abs=0.02)


def test_filtering_note_and_bootstrap_interval():
    pv = pd.concat([hourly("2024-01-01", "2024-05-01", -3.0), hourly("2024-05-02", "2024-09-01", -1.0)])
    rng = np.random.default_rng(0)
    pv = pv + rng.normal(0, 1.0, len(pv))
    all_times = pd.date_range("2024-01-01", "2024-09-01", freq="10min", tz=UTC)     # 6x the kept points
    e = Event("hull_clean", ts("2024-05-01"), ts("2024-05-01"))
    r = maintenance_effect(pv, e, ts("2024-01-01"), ts("2024-09-01"), all_times=all_times, bootstrap=200)
    assert any("lower bound" in n for n in r.notes)
    assert r.ci_low < r.value_pp < r.ci_high
    assert r.ci_low == pytest.approx(r.value_pp, abs=0.3)


def test_compute_indicators_lists_every_indicator_the_events_allow():
    events = [Event("dry_dock", ts("2023-01-01"), ts("2023-01-10")),
              Event("hull_clean", ts("2024-06-01"), ts("2024-06-01"), "clean")]
    pv = hourly("2023-01-11", "2025-01-11", -2.0)
    table = compute_indicators(pv, events, trigger_step="90D")
    kinds = table["indicator"].value_counts().to_dict()
    assert kinds["in_service_performance"] == 1
    assert kinds["maintenance_effect"] == 1
    assert kinds["maintenance_trigger"] >= 3
    assert "dry_docking_performance" not in kinds
    assert np.allclose(table["value_pp"], 0.0)


def test_second_dry_docking_gives_dry_docking_performance_and_no_empty_in_service():
    events = [Event("dry_dock", ts("2023-01-01"), ts("2023-01-10"), "first"),
              Event("dry_dock", ts("2025-01-01"), ts("2025-01-10"), "second")]
    pv = pd.concat([hourly("2023-01-11", "2025-01-01", -3.0), hourly("2025-01-11", "2026-01-11", -1.0)])
    table = compute_indicators(pv, events, trigger_step="90D")
    ddp = table[table["indicator"] == "dry_docking_performance"]
    assert len(ddp) == 1 and ddp["value_pp"].iloc[0] == pytest.approx(2.0)
    # The data end with the second docking's reference year, so only the first interval has an in-service value.
    assert table.loc[table["indicator"] == "in_service_performance", "event"].tolist() == ["first"]


def test_events_outside_the_data_give_no_maintenance_effect():
    pv = hourly("2024-01-01", "2024-03-01", -2.0)
    events = [Event("hull_clean", ts("2023-06-01"), ts("2023-06-01")),
              Event("hull_clean", ts("2024-02-01"), ts("2024-02-01"), "inside"),
              Event("hull_clean", ts("2024-08-01"), ts("2024-08-01"))]
    table = compute_indicators(pv, events)
    assert table["event"].tolist() == ["inside"]


def _mixed(before_share: float, after_share: float, clean: str, gain: float):
    """Ballast reads -7 pp and laden -13 pp against their curves (curve offsets); the share of
    ballast changes from before_share to after_share at the cleaning, which improves both by gain."""
    idx = pd.date_range("2024-01-01", "2024-09-01", freq="h", tz=UTC, inclusive="left")
    after = idx >= ts(clean)
    day = (idx - idx[0]).days.to_numpy()
    share = np.where(after, after_share, before_share)
    ballast = (day * 37 % 100) / 100 < share          # whole days in one condition
    pv = np.where(ballast, -7.0, -13.0) + np.where(after, gain, 0.0)
    return pd.Series(pv, index=idx), pd.Series(np.where(ballast, "ballast", "scantling"))


def test_by_condition_removes_a_change_of_loading_mix():
    pv, strata = _mixed(0.8, 0.2, "2024-05-01", gain=0.0)
    e = Event("hull_clean", ts("2024-05-01"), ts("2024-05-01"), "clean")
    pooled = compute_indicators(pv, [e])
    split = compute_indicators(pv, [e], strata=strata, bootstrap=50)
    assert pooled.value_pp.iloc[0] < -3.0                              # the mix alone looks like fouling
    assert split.value_pp.iloc[0] == pytest.approx(0.0, abs=1e-9)
    assert split.method.iloc[0] == "by_condition"
    parts = __import__("json").loads(split.conditions.iloc[0])
    assert set(parts) == {"ballast", "scantling"}
    assert sum(p["weight"] for p in parts.values()) == pytest.approx(1.0)


def test_by_condition_keeps_a_real_change_and_drops_thin_conditions():
    pv, strata = _mixed(0.5, 0.5, "2024-05-01", gain=1.5)
    strata[(pv.index >= ts("2024-03-01")) & (pv.index < ts("2024-03-01 05:00"))] = "part_laden"   # too few
    e = Event("hull_clean", ts("2024-05-01"), ts("2024-05-01"), "clean")
    r = compute_indicators(pv, [e], strata=strata, bootstrap=50)
    assert r.value_pp.iloc[0] == pytest.approx(1.5, abs=1e-9)
    assert r.ci_low.iloc[0] <= 1.5 <= r.ci_high.iloc[0]
    assert "part_laden: too few data" in r.notes.iloc[0]
