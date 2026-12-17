"""Figures of a run, written to <out>/figures/ and shown in report.html.

* speed_loss.png: daily mean of the performance value under reference
  conditions, one colour per reference curve (loading condition), a rolling
  mean, and the dry dockings and maintenance events of the vessel file.
* indicators.png: the ISO 19030 indicators with their 95 % intervals.
* maintenance_trigger.png: the maintenance trigger, window by window.
* data_funnel.png: the data points left after each step of the method.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.ticker  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import schema as s  # noqa: E402
from .constants import MAINTENANCE_MIN_DAYS  # noqa: E402

# Categorical slots in fixed order (validated for colour-vision deficiency), text inks and the diverging pair.
SERIES = ["#257de0", "#f47230", "#00b894"]
MARKERS = ["o", "s", "^"]
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
WORSE, BETTER = "#ec4647", "#257de0"
BAND = "#cce3fd"
DOCK = "#e4e4e4"
DOCK_LEAD_DAYS = 31          # the speed-loss figure reaches back to a dry docking this close before the data
ROLLING_DAYS = 90
ROLLING_MIN_DAYS = 21
LABELS = {"speed_loss": "Speed loss PV (%)", "power_increase": "Power increase PPV (%)"}
NAMES = {"speed_loss": "speed loss PV", "power_increase": "power increase PPV"}


def _style(ax) -> None:
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(TEXT_2)
    ax.tick_params(colors=TEXT_2, labelcolor=TEXT, labelsize=9)


def _title(fig, text: str) -> None:
    fig.suptitle(text, x=0.01, ha="left", fontsize=10, color=TEXT)


def _thousands(ax, axis: str = "x") -> None:
    fmt = matplotlib.ticker.FuncFormatter(lambda x, _: f"{x:,.0f}")
    (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(fmt)


def _events(ax, events, first, last, after_days: float = 0) -> None:
    """A vertical line at each event in the window, labelled just inside the top of the plot. The time in
    dry dock is shaded, together with the first after_days after it, and the line marks the day the ship
    left the dock."""
    shaded = False
    label = f"dry dock and the {after_days / 30:.0f} months after" if after_days else "in dry dock"
    for e in events:
        out = e.end + pd.Timedelta(days=1)
        if e.is_dry_dock and e.start < last and out + pd.Timedelta(days=after_days) > first:
            ax.axvspan(max(e.start, first), min(out + pd.Timedelta(days=after_days), last), color=DOCK, lw=0,
                       zorder=0, label=None if shaded else label)
            shaded = True
        at = e.end + pd.Timedelta(days=1) if e.is_dry_dock else e.start
        if not (first <= at <= last):
            continue
        ax.axvline(at, color=TEXT_2, lw=1.0, ls="-" if e.is_dry_dock else "--", zorder=1)
        ax.annotate(e.label or e.kind.replace("_", " "), xy=(at, 0.98), xycoords=("data", "axes fraction"),
                    xytext=(4, 0), textcoords="offset points", ha="left", va="top", fontsize=7.5, color=TEXT_2,
                    bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85), zorder=4)


def speed_loss(result, path: Path) -> bool:
    value = result.info["value"]
    ref = result.reference
    if ref.empty:
        return False
    fig, ax = plt.subplots(figsize=(11, 4.2), constrained_layout=True)
    series = ref.set_index(s.TIMESTAMP)
    present = set(ref["curve"].dropna()) if "curve" in ref else set()
    order = [c for c in result.info.get("curves", sorted(present)) if c in present]
    slots = {c: k for k, c in enumerate(result.info.get("curves", order))}
    for curve in order:
        part = series[series["curve"] == curve][value].resample("D").agg(["mean", "size"])
        part = part[part["size"] > 0]
        slot = slots[curve] % len(SERIES)
        ax.scatter(part.index, part["mean"], s=10 + 30 * part["size"] / max(part["size"].max(), 1),
                   color=SERIES[slot], marker=MARKERS[slot], alpha=0.55, linewidths=0, zorder=2,
                   label=f"daily mean, {curve} curve")
    # The rolling mean restarts at every event, so that it never averages across a cleaning or a docking.
    per_day = series[value].resample("D").mean()
    cuts = sorted({e.start.normalize() for e in result.events}
                  | {e.end.normalize() + pd.Timedelta(days=1) for e in result.events if e.is_dry_dock})
    segment = (np.searchsorted(pd.DatetimeIndex(cuts).as_unit("ns").asi8, per_day.index.as_unit("ns").asi8,
                               side="right") if cuts else np.zeros(len(per_day), int))
    for k, (_, part) in enumerate(per_day.groupby(segment)):
        roll = part.rolling(ROLLING_DAYS, min_periods=ROLLING_MIN_DAYS, center=True).mean()
        ax.plot(roll.index, roll.values, color=TEXT, lw=2.0, zorder=3,
                label=f"{ROLLING_DAYS}-day rolling mean" if k == 0 else None)
    ax.axhline(0, color=TEXT_2, lw=0.8)
    daily = series[value].resample("D").mean().dropna()
    lo, hi = daily.quantile([0.01, 0.99])
    pad = 0.15 * max(hi - lo, 1.0)
    ax.set_ylim(min(lo - pad, -1), max(hi + pad, 1))
    first = result.info["first_time"].normalize()
    last = result.info["last_time"].normalize() + pd.Timedelta(days=1)
    # Show the dry docking the data start from, if it ended shortly before them.
    before = [e.start for e in result.events
              if e.is_dry_dock and first - pd.Timedelta(days=DOCK_LEAD_DAYS) <= e.end + pd.Timedelta(days=1) <= first]
    first = min([first, *before]) - pd.Timedelta(days=3) if before else first
    ax.set_xlim(first, last)
    _style(ax)
    # Grey: the dry dock and the months after it, the reference period of the maintenance trigger (6.3.3.4).
    # Their mean is marked, so that every later point can be read against it.
    _events(ax, result.events, first, last, after_days=MAINTENANCE_MIN_DAYS)
    for e in result.events:
        if not e.is_dry_dock:
            continue
        a = e.end.normalize() + pd.Timedelta(days=1)
        b = a + pd.Timedelta(days=MAINTENANCE_MIN_DAYS)
        inside = series[value][(series.index >= a) & (series.index < b)]
        if inside.empty or b <= first or a >= last:
            continue
        mean = float(inside.mean())
        ax.hlines(mean, max(a, first), min(b, last), color=TEXT, lw=1.2, ls=(0, (4, 2)), zorder=4)
        ax.annotate(f"3-month mean {mean:+.1f} %", xy=(min(b, last), mean), xytext=(4, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=7.5, color=TEXT,
                    bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85), zorder=5)
    ax.set_ylabel(LABELS.get(value, value), color=TEXT)
    _title(fig, f"{result.vessel}: daily {NAMES.get(value, value)} under the ISO 19030-2 reference conditions")
    ax.legend(loc="lower left", fontsize=8, frameon=False, ncol=len(order) + 2)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def indicators(result, path: Path) -> bool:
    ind = result.indicators
    if ind.empty:
        return False
    ind = ind[(ind["indicator"] != "maintenance_trigger") & ind["value_pp"].notna()]
    if ind.empty:
        return False
    labels = [f"{r.indicator.replace('_', ' ').capitalize()}\n{r.event}" for r in ind.itertuples()]
    v = ind["value_pp"].to_numpy(float)
    lo = ind["ci_low"].to_numpy(float)
    hi = ind["ci_high"].to_numpy(float)
    worse = v < 0 if result.info["value"] == "speed_loss" else v > 0
    y = np.arange(len(ind))[::-1]
    fig, ax = plt.subplots(figsize=(9, 1.0 + 0.75 * len(ind)), constrained_layout=True)
    ax.barh(y, v, height=0.5, color=[WORSE if w else BETTER for w in worse], zorder=2)
    has_ci = np.isfinite(lo) & np.isfinite(hi)
    ax.errorbar(v[has_ci], y[has_ci], xerr=[v[has_ci] - lo[has_ci], hi[has_ci] - v[has_ci]], fmt="none",
                ecolor=TEXT, elinewidth=1.2, capsize=4, zorder=3)
    for yi, vi, low, high in zip(y, v, lo, hi):
        end = np.nanmin([vi, low]) if vi < 0 else np.nanmax([vi, high])
        ax.annotate(f"{vi:+.2f} pp", xy=(end, yi), xytext=(-6 if vi < 0 else 6, 0), textcoords="offset points",
                    ha="right" if vi < 0 else "left", va="center", fontsize=8.5, color=TEXT)
    ax.axvline(0, color=TEXT_2, lw=1.0)
    span = np.nanmax(np.abs(np.concatenate([v, lo[has_ci], hi[has_ci]]))) if len(v) else 1.0
    ax.set_xlim(-1.35 * span - 0.6, 1.35 * span + 0.6)
    ax.set_yticks(y, labels)
    _style(ax)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.grid(axis="y", visible=False)
    worse_word = "loss grew" if result.info["value"] == "speed_loss" else "power rose"
    ax.set_xlabel("Change in percentage points (red: worse, the " + worse_word + "; blue: better); bars show 95 % "
                  "intervals", color=TEXT, fontsize=9)
    _title(fig, f"{result.vessel}: ISO 19030 performance indicators")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def maintenance_trigger(result, path: Path) -> bool:
    ind = result.indicators
    trig = ind[ind["indicator"] == "maintenance_trigger"] if not ind.empty else ind
    if trig.empty or trig["value_pp"].notna().sum() < 2:
        return False
    fig, ax = plt.subplots(figsize=(11, 3.4), constrained_layout=True)
    # One line per dry-docking interval: each compares against the months after its own out-docking.
    for k, (_, g) in enumerate(trig.groupby("ref_start", sort=True)):
        g = g.sort_values("eval_end")
        x = pd.DatetimeIndex(g["eval_end"])
        ax.fill_between(x, g["ci_low"], g["ci_high"], color=BAND, lw=0, zorder=1,
                        label="95 % interval" if k == 0 else None)
        ax.plot(x, g["value_pp"], color=SERIES[0], lw=2.0, marker="o", ms=4, zorder=2,
                label="maintenance trigger" if k == 0 else None)
    ax.axhline(0, color=TEXT_2, lw=0.8)
    _style(ax)
    x = pd.DatetimeIndex(trig["eval_end"])
    first, last = x.min() - pd.Timedelta(days=15), x.max() + pd.Timedelta(days=15)
    ax.set_xlim(first, last)
    _events(ax, result.events, first, last, after_days=MAINTENANCE_MIN_DAYS)
    ax.set_ylabel("Change against the period\nafter dry dock (pp)", color=TEXT)
    _title(fig, f"{result.vessel}: maintenance trigger, each 3-month window against the 3 months after out-docking")
    ax.legend(loc="lower left", fontsize=8, frameon=False, ncol=3)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def indicator_periods(result, path: Path) -> bool:
    """The reference and evaluation period of each indicator on one time line, with the events that set them."""
    ind = result.indicators
    if ind.empty:
        return False
    docks = {e.end.normalize() + pd.Timedelta(days=1): e for e in result.events if e.is_dry_dock}
    rows = []
    for r in ind[ind["indicator"] != "maintenance_trigger"].itertuples():
        rows.append((r.ref_start, f"{r.indicator.replace('_', ' ').capitalize()}\n{r.event}",
                     r.ref_start, r.ref_end, r.eval_start, r.eval_end))
    for start, g in ind[ind["indicator"] == "maintenance_trigger"].groupby("ref_start", sort=True):
        latest = g.sort_values("eval_end").iloc[-1]
        dock = docks.get(pd.Timestamp(start))
        after = f"after {dock.label}" if dock is not None and dock.label else "latest window"
        rows.append((start, f"Maintenance trigger, latest window\n{after}",
                     latest.ref_start, latest.ref_end, latest.eval_start, latest.eval_end))
    if not rows:
        return False
    rows.sort(key=lambda r: (pd.Timestamp(r[0]), r[1]))
    y = np.arange(len(rows))[::-1]
    fig, ax = plt.subplots(figsize=(11, 1.4 + 0.62 * len(rows)), constrained_layout=True)
    for yi, (_, _, r0, r1, e0, e1) in zip(y, rows):
        ax.barh(yi, pd.Timestamp(r1) - pd.Timestamp(r0), left=pd.Timestamp(r0), height=0.5, color=BAND, zorder=2,
                label="reference period" if yi == y[0] else None)
        ax.barh(yi, pd.Timestamp(e1) - pd.Timestamp(e0), left=pd.Timestamp(e0), height=0.5, color=SERIES[0],
                zorder=2, label="evaluation period" if yi == y[0] else None)
    ax.set_yticks(y, [r[1] for r in rows], fontsize=8)
    starts = [pd.Timestamp(r[2]) for r in rows] + [result.info["first_time"].normalize()]
    ends = [pd.Timestamp(r[5]) for r in rows] + [result.info["last_time"].normalize() + pd.Timedelta(days=1)]
    first, last = min(starts) - pd.Timedelta(days=20), max(ends) + pd.Timedelta(days=20)
    ax.set_xlim(first, last)
    ax.set_ylim(y.min() - 0.6, y.max() + 1.3)                 # room for the event labels at the top
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    _events(ax, result.events, first, last)
    _title(fig, f"{result.vessel}: the periods each indicator compares, set by the events "
                "(grey: dry dock; dashed: maintenance)")
    fig.legend(loc="outside lower left", fontsize=8, frameon=False, ncol=3)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def data_funnel(result, path: Path) -> bool:
    f = result.funnel
    if f.empty:
        return False
    y = np.arange(len(f))[::-1]
    n = f["remaining"].to_numpy(float)
    fig, ax = plt.subplots(figsize=(9, 0.9 + 0.36 * len(f)), constrained_layout=True)
    ax.barh(y, n, height=0.6, color=SERIES[0], zorder=2)
    first = max(n[0], 1)
    for yi, ni in zip(y, n):
        ax.text(ni, yi, f"  {int(ni):,} ({100 * ni / first:.0f} %)", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(y, [f"{st}  [{cl}]" for st, cl in zip(f["step"], f["clause"])], fontsize=8)
    ax.set_xlim(0, first * 1.3)
    _style(ax)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Data points left", color=TEXT, fontsize=9)
    _thousands(ax)
    _title(fig, f"{result.vessel}: data funnel, from the data file to the reference data set")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def make_figures(result, out: Path) -> list[tuple[str, str]]:
    """Write every figure the result allows; returns (path relative to out, caption) pairs."""
    folder = Path(out) / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name, maker, caption in (
        ("speed_loss.png", speed_loss, "Daily mean performance value under reference conditions, by reference "
                                       "curve, with a rolling mean and the vessel's events."),
        ("indicators.png", indicators, "ISO 19030 performance indicators with 95 % intervals."),
        ("maintenance_trigger.png", maintenance_trigger, "Maintenance trigger over time."),
        ("indicator_periods.png", indicator_periods, "The reference and evaluation periods of each indicator, "
                                                     "set by the dry dockings and maintenance events."),
        ("data_funnel.png", data_funnel, "Data points left after each step of the method."),
    ):
        if maker(result, folder / name):
            made.append((f"figures/{name}", caption))
    return made
