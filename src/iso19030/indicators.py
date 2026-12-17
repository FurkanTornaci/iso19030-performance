"""Performance indicators, ISO 19030-2 clauses 6.3.3 and 6.3.5.

All four indicators are the difference between the average performance value
of an evaluation period and that of one or more reference periods, Formula (9):

    PI = mean(PV, evaluation) - mean over reference periods of mean(PV, period)

The reference average weights each reference period equally, Formula (7). With
speed loss as the value, a negative PI means the hull and propeller got worse;
with the Annex K power increase, a positive PI means they got worse.

Periods (6.3.3):
* dry-docking performance: the year after the latest out-docking against the
  year after each earlier out-docking;
* in-service performance: the first year after out-docking against the rest of
  the dry-docking interval, each at least one year;
* maintenance trigger: the period after out-docking against a moving window
  later in the same interval, each at least three months;
* maintenance effect: the period before a maintenance event against the period
  after it, each at least three months.

Periods shorter than these minimums are computed but noted; ISO 19030-3
(6.3.3) allows them if they are shown to be representative.

By loading condition (method "by_condition", outside the standard): when the
reference curves fit the ship unequally, each curve carries its own offset, and
a change in the share of ballast and laden sailing between two periods moves
the pooled indicator by itself. Given the condition of each data point (the
reference curve it was compared with), the indicator is then formed for each
condition separately and the conditions are combined with weights
1 / (1/days_ref + 1/days_eval), the inverse of the variance of a difference of
two day-averaged means. A condition needs MIN_CONDITION_POINTS points and
MIN_CONDITION_DAYS days in every period; others are left out and noted. The
offset of each curve cancels, as both periods are compared with the same curve.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Sequence

import numpy as np
import pandas as pd

from .config import Event
from .constants import (
    DRY_DOCKING_PERIOD_DAYS,
    EXPECTED_ACCURACY_PP,
    FILTERED_SHARE_WARNING,
    IN_SERVICE_MIN_DAYS,
    MAINTENANCE_MIN_DAYS,
)

DAY = pd.Timedelta(days=1)
MIN_CONDITION_POINTS = 100      # 50 min at 30 s; ISO 19030-2 sets no minimum (6.3.3.4)
MIN_CONDITION_DAYS = 3


@dataclass
class Indicator:
    indicator: str
    event: str
    value_pp: float
    reference_mean: float
    evaluation_mean: float
    ref_start: pd.Timestamp
    ref_end: pd.Timestamp
    n_ref: int
    eval_start: pd.Timestamp
    eval_end: pd.Timestamp
    n_eval: int
    ci_low: float = np.nan
    ci_high: float = np.nan
    expected_accuracy_pp: float = np.nan
    notes: list[str] = field(default_factory=list)
    method: str = "pooled"
    conditions: dict = field(default_factory=dict)

    def as_row(self) -> dict:
        d = asdict(self)
        d["notes"] = "; ".join(self.notes)
        d["conditions"] = json.dumps(self.conditions) if self.conditions else ""
        return d


def _slice(pv: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    return pv[(pv.index >= start) & (pv.index < end)].dropna()


def _day_bootstrap(periods_ref: Sequence[pd.Series], period_eval: pd.Series, n: int, seed: int) -> tuple[float, float]:
    """95 % interval of the PI from resampling whole days within each period, which
    keeps the correlation between data points of the same day."""
    out = _draws(periods_ref, period_eval, n, np.random.default_rng(seed))
    if out is None:
        return np.nan, np.nan
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def _draws(periods_ref: Sequence[pd.Series], period_eval: pd.Series, n: int, rng) -> np.ndarray | None:
    """Bootstrap draws of the PI, resampling whole days within each period."""
    if n <= 0 or period_eval.empty or any(p.empty for p in periods_ref):
        return None

    def daily(p: pd.Series):
        g = p.groupby(p.index.floor("D"))
        return g.sum().to_numpy(), g.size().to_numpy()

    ev_s, ev_c = daily(period_eval)
    refs = [daily(p) for p in periods_ref]
    out = np.empty(n)
    for b in range(n):
        i = rng.integers(0, len(ev_s), len(ev_s))
        ev = ev_s[i].sum() / ev_c[i].sum()
        rm = []
        for s_, c_ in refs:
            j = rng.integers(0, len(s_), len(s_))
            rm.append(s_[j].sum() / c_[j].sum())
        out[b] = ev - np.mean(rm)
    return out


def _filtered_note(all_times: pd.DatetimeIndex | None, start, end, n_kept: int, label: str) -> list[str]:
    if all_times is None:
        return []
    n_all = int(((all_times >= start) & (all_times < end)).sum())
    if n_all and 1.0 - n_kept / n_all > FILTERED_SHARE_WARNING:
        return [f"reference conditions removed {100 * (1 - n_kept / n_all):.0f} % of the {label} data; "
                "the stated accuracy is a lower bound (6.3.3.4)"]
    return []


def _days(p: pd.Series) -> int:
    return int(p.index.floor("D").nunique()) if len(p) else 0


def _compare_by_condition(name: str, event_label: str, pv: pd.Series, strata: pd.Series,
                          refs: list[tuple[pd.Timestamp, pd.Timestamp]], ev: tuple[pd.Timestamp, pd.Timestamp],
                          min_days: float, bootstrap: int, seed: int, notes: list[str]) -> Indicator:
    """The indicator per loading condition and their weighted combination."""
    rng = np.random.default_rng(seed)
    parts: dict[str, dict] = {}
    used = []
    for c in sorted(strata.dropna().unique()):
        sub = pv[(strata == c).to_numpy()]
        ref_c = [_slice(sub, a, b) for a, b in refs]
        ev_c = _slice(sub, *ev)
        entry = {"n_ref": int(sum(len(p) for p in ref_c)), "n_eval": len(ev_c),
                 "days_ref": int(sum(_days(p) for p in ref_c)), "days_eval": _days(ev_c)}
        enough = (all(len(p) >= MIN_CONDITION_POINTS and _days(p) >= MIN_CONDITION_DAYS for p in ref_c)
                  and len(ev_c) >= MIN_CONDITION_POINTS and _days(ev_c) >= MIN_CONDITION_DAYS)
        if enough:
            ref_mean = float(np.mean([p.mean() for p in ref_c]))
            ev_mean = float(ev_c.mean())
            draws = _draws(ref_c, ev_c, bootstrap, rng)
            entry.update(value_pp=ev_mean - ref_mean, reference_mean=ref_mean, evaluation_mean=ev_mean,
                         weight=1.0 / (1.0 / entry["days_ref"] + 1.0 / entry["days_eval"]),
                         ci_low=float(np.percentile(draws, 2.5)) if draws is not None else None,
                         ci_high=float(np.percentile(draws, 97.5)) if draws is not None else None)
            used.append((c, entry, draws))
        elif entry["n_ref"] or entry["n_eval"]:
            notes.append(f"{c}: too few data in one period ({entry['n_ref']:,} reference and "
                         f"{entry['n_eval']:,} evaluation points); left out")
        parts[str(c)] = entry
    value = ref_mean = ev_mean = lo = hi = np.nan
    if used:
        w = np.array([e["weight"] for _, e, _ in used])
        w = w / w.sum()
        for (_, e, _), wi in zip(used, w):
            e["weight"] = float(wi)
        value = float(sum(wi * e["value_pp"] for (_, e, _), wi in zip(used, w)))
        ref_mean = float(sum(wi * e["reference_mean"] for (_, e, _), wi in zip(used, w)))
        ev_mean = float(sum(wi * e["evaluation_mean"] for (_, e, _), wi in zip(used, w)))
        if all(d is not None for _, _, d in used):
            combined = sum(wi * d for wi, (_, _, d) in zip(w, used))
            lo, hi = float(np.percentile(combined, 2.5)), float(np.percentile(combined, 97.5))
    else:
        notes.append("no loading condition has enough data in both periods")
    notes += _period_notes(refs, ev, min_days)
    return Indicator(
        indicator=name, event=event_label, value_pp=value, reference_mean=ref_mean, evaluation_mean=ev_mean,
        ref_start=refs[0][0], ref_end=refs[-1][1], n_ref=int(sum(e["n_ref"] for _, e, _ in used)),
        eval_start=ev[0], eval_end=ev[1], n_eval=int(sum(e["n_eval"] for _, e, _ in used)), ci_low=lo, ci_high=hi,
        expected_accuracy_pp=EXPECTED_ACCURACY_PP[name], notes=notes, method="by_condition", conditions=parts,
    )


def _period_notes(refs, ev, min_days: float) -> list[str]:
    notes = [f"reference period {a:%Y-%m-%d} to {b:%Y-%m-%d} is shorter than {min_days:g} days"
             for a, b in refs if (b - a) / DAY < min_days - 0.5]
    if (ev[1] - ev[0]) / DAY < min_days - 0.5:
        notes.append(f"evaluation period {ev[0]:%Y-%m-%d} to {ev[1]:%Y-%m-%d} is shorter than {min_days:g} days")
    return notes


def _compare(name: str, event_label: str, pv: pd.Series, refs: list[tuple[pd.Timestamp, pd.Timestamp]],
             ev: tuple[pd.Timestamp, pd.Timestamp], min_days: float, all_times, bootstrap: int, seed: int,
             notes: list[str] | None = None, strata: pd.Series | None = None) -> Indicator:
    notes = list(notes or [])
    if strata is not None:
        return _compare_by_condition(name, event_label, pv, strata, refs, ev, min_days, bootstrap, seed, notes)
    ref_series = [_slice(pv, a, b) for a, b in refs]
    ev_series = _slice(pv, *ev)
    ref_means = [p.mean() for p in ref_series if not p.empty]
    ref_mean = float(np.mean(ref_means)) if ref_means else np.nan
    ev_mean = float(ev_series.mean()) if not ev_series.empty else np.nan
    for (a, b), p in zip(refs, ref_series):
        if (b - a) / DAY < min_days - 0.5:
            notes.append(f"reference period {a:%Y-%m-%d} to {b:%Y-%m-%d} is shorter than {min_days:g} days")
        if p.empty:
            notes.append(f"no data under reference conditions from {a:%Y-%m-%d} to {b:%Y-%m-%d}")
        notes += _filtered_note(all_times, a, b, len(p), "reference")
    if (ev[1] - ev[0]) / DAY < min_days - 0.5:
        notes.append(f"evaluation period {ev[0]:%Y-%m-%d} to {ev[1]:%Y-%m-%d} is shorter than {min_days:g} days")
    if ev_series.empty:
        notes.append("no data under reference conditions in the evaluation period")
    notes += _filtered_note(all_times, ev[0], ev[1], len(ev_series), "evaluation")
    lo, hi = _day_bootstrap(ref_series, ev_series, bootstrap, seed)
    return Indicator(
        indicator=name, event=event_label, value_pp=ev_mean - ref_mean, reference_mean=ref_mean, evaluation_mean=ev_mean,
        ref_start=refs[0][0], ref_end=refs[-1][1], n_ref=int(sum(len(p) for p in ref_series)),
        eval_start=ev[0], eval_end=ev[1], n_eval=len(ev_series), ci_low=lo, ci_high=hi,
        expected_accuracy_pp=EXPECTED_ACCURACY_PP[name], notes=notes,
    )


def back_in_service(event: Event) -> pd.Timestamp:
    """Start of the day after the event's last day."""
    return event.end.normalize() + DAY


def dry_docking_performance(pv: pd.Series, dry_dockings: Sequence[Event], data_end: pd.Timestamp,
                            all_times=None, bootstrap: int = 0, seed: int = 19030,
                            strata: pd.Series | None = None) -> Indicator | None:
    """6.3.3.2: the year after the latest out-docking against the years after the earlier ones."""
    docks = sorted(dry_dockings, key=lambda e: e.end)
    if len(docks) < 2:
        return None
    year = pd.Timedelta(days=DRY_DOCKING_PERIOD_DAYS)
    refs = [(back_in_service(d), back_in_service(d) + year) for d in docks[:-1]]
    start = back_in_service(docks[-1])
    ev = (start, min(start + year, data_end))
    return _compare("dry_docking_performance", docks[-1].label or f"dry dock {docks[-1].end:%Y-%m-%d}", pv, refs, ev,
                    DRY_DOCKING_PERIOD_DAYS, all_times, bootstrap, seed, strata=strata)


def in_service_performance(pv: pd.Series, dry_dock: Event, interval_end: pd.Timestamp, all_times=None,
                           bootstrap: int = 0, seed: int = 19030,
                           reference_days: float = IN_SERVICE_MIN_DAYS, strata: pd.Series | None = None) -> Indicator:
    """6.3.3.3: the first year after out-docking against the rest of the interval."""
    start = back_in_service(dry_dock)
    split = start + pd.Timedelta(days=reference_days)
    return _compare("in_service_performance", dry_dock.label or f"dry dock {dry_dock.end:%Y-%m-%d}", pv,
                    [(start, split)], (split, interval_end), IN_SERVICE_MIN_DAYS, all_times, bootstrap, seed,
                    strata=strata)


def maintenance_trigger(pv: pd.Series, dry_dock: Event, at: Sequence[pd.Timestamp], all_times=None,
                        reference_days: float = MAINTENANCE_MIN_DAYS, evaluation_days: float = MAINTENANCE_MIN_DAYS,
                        bootstrap: int = 0, seed: int = 19030, strata: pd.Series | None = None) -> list[Indicator]:
    """6.3.3.4: the period after out-docking against a moving window ending at each time in ``at``."""
    start = back_in_service(dry_dock)
    ref = (start, start + pd.Timedelta(days=reference_days))
    out = []
    for t in at:
        ev = (max(ref[1], t - pd.Timedelta(days=evaluation_days)), t)
        if ev[1] <= ev[0]:
            continue
        out.append(_compare("maintenance_trigger", f"window ending {t:%Y-%m-%d}", pv, [ref], ev,
                            MAINTENANCE_MIN_DAYS, all_times, bootstrap, seed, strata=strata))
    return out


def maintenance_effect(pv: pd.Series, event: Event, interval_start: pd.Timestamp, interval_end: pd.Timestamp,
                       all_times=None, days: float = MAINTENANCE_MIN_DAYS, bootstrap: int = 0,
                       seed: int = 19030, strata: pd.Series | None = None) -> Indicator:
    """6.3.3.5: the period before a maintenance event against the period after it.
    Periods are cut at the neighbouring events so that each covers one hull condition."""
    span = pd.Timedelta(days=days)
    ref = (max(event.start.normalize() - span, interval_start), event.start.normalize())
    after = back_in_service(event)
    ev = (after, min(after + span, interval_end))
    notes = []
    if ref[0] > event.start.normalize() - span:
        notes.append("reference period cut at the previous event")
    if ev[1] < after + span:
        notes.append("evaluation period cut at the next event or the end of the data")
    label = event.label or f"{event.kind} {event.start:%Y-%m-%d}"
    return _compare("maintenance_effect", label, pv, [ref], ev, MAINTENANCE_MIN_DAYS, all_times, bootstrap, seed, notes,
                    strata=strata)


def compute_indicators(pv: pd.Series, events: Sequence[Event], all_times: pd.DatetimeIndex | None = None,
                       data_end: pd.Timestamp | None = None, trigger_step: str = "30D",
                       bootstrap: int = 0, seed: int = 19030, strata: pd.Series | None = None) -> pd.DataFrame:
    """Every indicator the events and data allow, as one table.

    pv: performance values under reference conditions, indexed by UTC time.
    all_times: time stamps of the prepared data set before the reference
        conditions, used for the 75 % filtering note of 6.3.3.4.
    strata: the loading condition of each value (same order as pv), e.g. the
        name of the reference curve; when given, every indicator is formed by
        loading condition (see the module notes) instead of pooled.
    """
    if strata is not None:
        frame = pd.DataFrame({"pv": pv.to_numpy(), "c": pd.Series(strata).to_numpy()}, index=pv.index)
        frame = frame.sort_index().dropna(subset=["pv"])
        pv, strata = frame["pv"], frame["c"]
    else:
        pv = pv.sort_index().dropna()
    if pv.empty:
        return pd.DataFrame()
    data_end = data_end or (pv.index.max().normalize() + DAY)
    events = sorted(events, key=lambda e: e.start)
    docks = [e for e in events if e.is_dry_dock]
    rows: list[Indicator] = []

    ddp = dry_docking_performance(pv, docks, data_end, all_times, bootstrap, seed, strata=strata)
    if ddp is not None:
        rows.append(ddp)

    for k, dock in enumerate(docks):
        next_dock = docks[k + 1].start.normalize() if k + 1 < len(docks) else data_end
        start = back_in_service(dock)
        if start >= data_end:
            continue
        if pv.index.min() > start + pd.Timedelta(days=MAINTENANCE_MIN_DAYS):
            # The data begin after the reference period; no indicator of this interval can be formed.
            continue
        interval_end = min(next_dock, data_end)
        if start + pd.Timedelta(days=IN_SERVICE_MIN_DAYS) < interval_end:
            # Only once the interval runs past its reference year is there anything to evaluate.
            rows.append(in_service_performance(pv, dock, interval_end, all_times, bootstrap, seed, strata=strata))
        first = start + pd.Timedelta(days=2 * MAINTENANCE_MIN_DAYS)
        ends = pd.date_range(first, min(next_dock, data_end), freq=trigger_step)
        rows += maintenance_trigger(pv, dock, list(ends), all_times, bootstrap=bootstrap, seed=seed, strata=strata)

    data_start = pv.index.min().normalize()
    for e in (e for e in events if not e.is_dry_dock):
        if not (data_start < e.start.normalize() < data_end):
            continue                                   # the data do not cover both sides of the event
        before = [x for x in events if x.end < e.start]
        after = [x for x in events if x.start > e.end]
        interval_start = back_in_service(before[-1]) if before else data_start
        interval_end = after[0].start.normalize() if after else data_end
        rows.append(maintenance_effect(pv, e, interval_start, interval_end, all_times, bootstrap=bootstrap, seed=seed,
                                       strata=strata))

    return pd.DataFrame([r.as_row() for r in rows])
