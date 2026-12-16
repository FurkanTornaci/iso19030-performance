"""The processing flow of ISO 19030-2, from a ship data file to performance indicators.

    ship data file
      -> 1 compile      5.4.4, Annex B, Annex E    power, mean draught and trim, wind source, displacement
      -> 2 validate     5.4.5, Annexes I and J     10-min blocks, missing values, outliers, steady state
      -> 3 environment  Table 1                    water depth, water and air temperature, air pressure
      -> 4 correct      5.4.6, Annexes E and G     wind resistance correction of delivered power
      -> 5 prepare      5.4.7, 4.5, Annex K        reference curve, expected speed and power, PV and PPV
      -> 6 reference    6.3.2                      reference conditions
      -> 7 indicators   6.3.3, 6.3.5               the four performance indicators

Everything comes from the ship data file and the vessel file; nothing is
fetched. Each stage keeps its counts in a funnel, and every choice that departs
from ISO 19030-2 is collected as a deviation to document under ISO 19030-3.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import schema as s
from .blocks import validate
from .config import Event, Vessel
from .constants import DISPLACEMENT_TOLERANCE, KNOT, MAX_SAMPLING_INTERVAL_S, TRIM_TOLERANCE_LPP
from .indicators import compute_indicators
from .io import sampling_interval_seconds
from .performance import performance_values
from .reference import ReferenceLimits, reference_conditions
from .wind import apply_wind_correction, true_wind_from_relative

VALUE_COLUMNS = {"speed_loss": "speed loss PV (%), 5.4.7", "power_increase": "power increase PPV (%), Annex K"}
TEXT_COLUMNS = (s.LOADING_CONDITION,)


@dataclass
class Options:
    """Run settings. The defaults follow ISO 19030-2 wherever it sets a rule."""

    limits: ReferenceLimits = field(default_factory=ReferenceLimits)
    # Data points below this speed over ground, or with no power, are set aside
    # before validation. They would fail the curve range in 6.3.2 anyway; this
    # only saves work. Not an ISO 19030 rule.
    min_sog_kn: float = 3.0
    # Blocks must keep this share of the samples a full block would hold.
    min_block_fraction: float = 0.5
    # "samples": a data point per sample, as in 5.4.4.4.
    # "blocks": a data point per valid 10-min block (block means).
    data_points: str = "samples"
    # "auto" uses relative wind (Annex E) where it is given throughout, else
    # true wind. "relative" or "true" force one.
    wind_source: str = "auto"
    # "auto": the displacement column of the data file, with the vessel file's
    # displacement table where a row has none. "table" or "file" force one.
    displacement_source: str = "auto"
    value: str = "speed_loss"
    bootstrap: int = 200
    trigger_step: str = "30D"
    # Also form every indicator within each reference curve (loading
    # condition): ballast against ballast, laden against laden. Not part of
    # ISO 19030; saved beside the pooled indicators, which stay the ISO result.
    by_condition: bool = True


@dataclass
class Result:
    vessel: str
    info: dict
    funnel: pd.DataFrame
    blocks: pd.DataFrame
    prepared: pd.DataFrame
    reference: pd.DataFrame
    indicators: pd.DataFrame
    deviations: list[str]
    sources: dict[str, str]
    indicators_by_condition: pd.DataFrame = field(default_factory=pd.DataFrame)
    events: list[Event] = field(default_factory=list)

    def daily(self) -> pd.DataFrame:
        """Daily mean of the performance value under reference conditions, with the point count."""
        value = self.info["value"]
        if self.reference.empty:
            return pd.DataFrame(columns=["date", value, "points"])
        g = self.reference.set_index(s.TIMESTAMP)[value].resample("D")
        d = pd.DataFrame({value: g.mean(), "points": g.size()})
        d = d[d["points"] > 0]
        d.index = d.index.date
        return d.rename_axis("date").reset_index()

    def save(self, outdir: str | Path, figures: bool = True) -> Path:
        """Write the tables, the figures and the reports (report.md and report.html) to a folder."""
        out = Path(outdir)
        out.mkdir(parents=True, exist_ok=True)
        self.blocks.to_parquet(out / "blocks.parquet", index=False)
        self.prepared.to_parquet(out / "prepared.parquet", index=False)
        self.reference.to_parquet(out / "reference.parquet", index=False)
        self.funnel.to_csv(out / "funnel.csv", index=False)
        self.indicators.to_csv(out / "indicators.csv", index=False)
        self.daily().to_csv(out / "daily_values.csv", index=False)
        if not self.indicators_by_condition.empty:
            self.indicators_by_condition.to_csv(out / "indicators_by_condition.csv", index=False)
        (out / "run.json").write_text(json.dumps({**self.info, "deviations": self.deviations}, indent=2, default=str))
        made: list[tuple[str, str]] = []
        if figures:
            from .plots import make_figures

            made = make_figures(self, out)
        (out / "report.md").write_text(self.report(made))
        from .report import markdown_to_html

        (out / "report.html").write_text(markdown_to_html(self.report(made), out, title=f"ISO 19030: {self.vessel}"))
        return out

    def report(self, figures: list[tuple[str, str]] | None = None) -> str:
        i = self.info
        lines = [
            f"# ISO 19030 analysis: {self.vessel}",
            "",
            f"Run {i['run_at']} with iso19030 {i['version']}. Performance value: {VALUE_COLUMNS[i['value']]}.",
            "",
        ]
        if figures:
            lines += ["## Figures", ""]
            for path, caption in figures:
                lines += [f"![{caption}]({path})", "", f"*{caption}*", ""]
        lines += [
            "## Data",
            "",
            f"- Period: {i['first_time']:%Y-%m-%d %H:%M} to {i['last_time']:%Y-%m-%d %H:%M} UTC",
            f"- Files: {i.get('n_files') or 'n/a'}",
            f"- Median sampling interval: {i['sampling_interval_s']:.0f} s (ISO 19030-2 asks for 15 s or less)",
            f"- Data points: {i['data_points']}",
            f"- Delivered power: {i['power_source']}",
            f"- Wind: {i['wind_source']}; displacement: {i['displacement_source']}",
            f"- Water depth: {i['depth_source']}; water temperature: {i['water_temperature_source']}; "
            f"air temperature and pressure: {i['air_source']}",
            "",
            "## Data funnel",
            "",
            "| Step | Clause | Data points | Share of retrieved |",
            "| --- | --- | ---: | ---: |",
        ]
        first = max(int(self.funnel["remaining"].iloc[0]), 1)
        for r in self.funnel.itertuples(index=False):
            lines.append(f"| {r.step} | {r.clause} | {r.remaining:,} | {100 * r.remaining / first:.1f} % |")
        lines += ["", "## Performance indicators", ""]
        if self.indicators.empty:
            lines.append("No indicator could be formed from these data and events.")
        else:
            lines += ["With speed loss as the value, a negative value means the hull and propeller performed worse "
                      "in the evaluation period than in the reference period.", "",
                      "| Indicator | Event | Value (pp) | 95 % interval | Reference | Evaluation | Notes |",
                      "| --- | --- | ---: | --- | --- | --- | --- |"]
            for r in self.indicators.itertuples(index=False):
                ci = "" if np.isnan(r.ci_low) else f"{r.ci_low:+.2f} to {r.ci_high:+.2f}"
                value = "n/a" if np.isnan(r.value_pp) else f"{r.value_pp:+.2f}"
                lines.append(
                    f"| {r.indicator.replace('_', ' ')} | {r.event} | {value} | {ci} | "
                    f"{r.ref_start:%Y-%m-%d} to {r.ref_end:%Y-%m-%d} (n={r.n_ref:,}) | "
                    f"{r.eval_start:%Y-%m-%d} to {r.eval_end:%Y-%m-%d} (n={r.n_eval:,}) | {r.notes} |")
        if not self.indicators_by_condition.empty:
            rows = [(r, json.loads(r.conditions) if r.conditions else {})
                    for r in self.indicators_by_condition.itertuples(index=False)]
            curves = list(dict.fromkeys(c for _, parts in rows for c in parts))
            lines += ["", "## Indicators by loading condition (outside ISO 19030)", "",
                      "Each indicator formed separately within every reference curve: ballast against ballast, "
                      "laden against laden. A change in the share of ballast and laden sailing does not move "
                      "these values. Read them beside the ISO indicators above. "
                      "A curve is left out (—) when it has fewer than 100 points on 3 days in one period.", "",
                      "| Indicator | Event | " + " | ".join(f"{c} (pp, 95 %)" for c in curves) + " |",
                      "| --- | --- | " + " | ".join("---" for _ in curves) + " |"]
            for r, parts in rows:
                cells = []
                for c in curves:
                    e = parts.get(c, {})
                    if "value_pp" not in e:
                        cells.append("—")
                    elif np.isnan(e.get("ci_low", np.nan)):
                        cells.append(f"{e['value_pp']:+.2f}")
                    else:
                        cells.append(f"{e['value_pp']:+.2f} ({e['ci_low']:+.2f} to {e['ci_high']:+.2f})")
                lines.append(f"| {r.indicator.replace('_', ' ')} | {r.event} | " + " | ".join(cells) + " |")
        ct = i.get("curve_by_condition")
        if ct:
            conds = sorted({k for row in ct.values() for k in row})
            lines += ["", "## Reference data points by curve and loading condition", "",
                      "| Curve | " + " | ".join(conds) + " |", "| --- | " + " | ".join("---:" for _ in conds) + " |"]
            lines += [f"| {c} | " + " | ".join(f"{row.get(k, 0):,}" for k in conds) + " |" for c, row in ct.items()]
        lines += ["", "## Deviations from ISO 19030-2 to document under ISO 19030-3", ""]
        lines += [f"- {d}" for d in self.deviations] or ["- None found."]
        if self.sources:
            lines += ["", "## Sources of ship data", ""]
            lines += [f"- {k}: {v}" for k, v in self.sources.items()]
        return "\n".join(lines) + "\n"


def _present(df: pd.DataFrame, col: str) -> bool:
    return col in df.columns and df[col].notna().any()


class Pipeline:
    def __init__(self, vessel: Vessel, options: Options | None = None):
        self.vessel = vessel
        self.options = options or Options()

    # ------------------------------------------------------------------ 1 compile
    def compile(self, raw: pd.DataFrame, info: dict, dev: list[str]) -> pd.DataFrame:
        v, o = self.vessel, self.options
        d = raw.sort_values(s.TIMESTAMP, kind="stable").reset_index(drop=True).copy()
        info["sampling_interval_s"] = sampling_interval_seconds(d[s.TIMESTAMP])
        if info["sampling_interval_s"] > MAX_SAMPLING_INTERVAL_S:
            dev.append(f"Sampling interval is {info['sampling_interval_s']:.0f} s; ISO 19030-2 Table 2 asks for 15 s "
                       "or less (ISO 19030-3, 5.2).")

        if v.twin_screw:
            for p, q, n in ((s.POWER_PORT, s.TORQUE_PORT, s.RPM_PORT), (s.POWER_STBD, s.TORQUE_STBD, s.RPM_STBD)):
                if not _present(d, p) and _present(d, q) and _present(d, n):
                    d[p] = d[q] * 2 * np.pi / 60.0 * d[n]
            d[s.POWER] = d[s.POWER_PORT] + d[s.POWER_STBD]       # 5.4.4.3
            d[s.RPM] = (d[s.RPM_PORT] + d[s.RPM_STBD]) / 2.0
        elif not _present(d, s.POWER) and _present(d, s.TORQUE) and _present(d, s.RPM):
            d[s.POWER] = d[s.TORQUE] * 2 * np.pi / 60.0 * d[s.RPM]   # Annex B, Formula (B.1)
            info["power_source"] = "shaft torque and rpm (Annex B)"
        info.setdefault("power_source", "delivered power column")

        needed = [s.STW, s.POWER, s.SOG, s.HEADING, s.RPM, s.DRAUGHT_FWD, s.DRAUGHT_AFT]
        missing = [c for c in needed if not _present(d, c)]
        if missing:
            raise ValueError(f"the data file lacks {missing}; see templates/DATA_FORMAT.md")

        d[s.DRAUGHT_MEAN] = (d[s.DRAUGHT_FWD] + d[s.DRAUGHT_AFT]) / 2.0
        d[s.TRIM] = d[s.DRAUGHT_AFT] - d[s.DRAUGHT_FWD]
        typical = d[s.DRAUGHT_MEAN].median()
        if typical > 3 * v.design_draught:
            raise ValueError(
                f"the median draught is {typical:.0f}, against a design draught of {v.design_draught} m; "
                "the draughts are probably in centimetres. Give them in metres.")

        # Wind: one source for the whole record, so both periods use the same sensor (4.4).
        has_rel = _present(d, s.REL_WIND_SPEED) and _present(d, s.REL_WIND_DIR)
        has_true = _present(d, s.TRUE_WIND_SPEED) and _present(d, s.TRUE_WIND_DIR)
        rel_cover = float(d[s.REL_WIND_SPEED].notna().mean()) if has_rel else 0.0
        true_cover = float(d[s.TRUE_WIND_SPEED].notna().mean()) if has_true else 0.0
        if o.wind_source == "relative":
            use_rel = True
        elif o.wind_source == "true":
            use_rel = False
        else:
            use_rel = has_rel and (not has_true or rel_cover >= 0.95 * true_cover)
        if use_rel:
            if not has_rel:
                raise ValueError("wind_source='relative' but the data file has no relative wind")
            d[s.TRUE_WIND_SPEED], d[s.TRUE_WIND_DIR] = true_wind_from_relative(
                d[s.REL_WIND_SPEED], d[s.REL_WIND_DIR], d[s.SOG] * KNOT, d[s.HEADING])
            info["wind_source"] = "relative wind, true wind by Annex E"
        elif has_true:
            info["wind_source"] = "true wind from the data file"
            dev.append("True wind is taken from the data file, not computed from relative wind by Annex E"
                       + (f" (relative wind is given for {100 * rel_cover:.0f} % of the record only)" if has_rel else "")
                       + ".")
        else:
            raise ValueError("the data file has neither relative nor true wind speed and direction")

        # Displacement: the data file's column, the vessel file's table where a row has none.
        if o.displacement_source not in ("auto", "table", "file"):
            raise ValueError("displacement_source must be 'auto', 'table' or 'file'")
        has_file = _present(d, s.DISPLACEMENT)
        table = v.displacement_table
        if o.displacement_source == "table" or (o.displacement_source == "auto" and not has_file):
            if table is None:
                raise ValueError("no displacement: give a displacement column in the data file or a displacement "
                                 "table in the vessel file")
            d[s.DISPLACEMENT] = table(d[s.DRAUGHT_MEAN].to_numpy(), d[s.TRIM].to_numpy())
            info["displacement_source"] = "displacement table of the vessel file at the given draughts"
        elif not has_file:
            raise ValueError("displacement_source='file' but the data file has no displacement")
        else:
            cover = float(d[s.DISPLACEMENT].notna().mean())
            info["displacement_source"] = "displacement column of the data file"
            if o.displacement_source == "auto" and table is not None and cover < 1.0:
                gap = d[s.DISPLACEMENT].isna()
                d.loc[gap, s.DISPLACEMENT] = table(d.loc[gap, s.DRAUGHT_MEAN].to_numpy(),
                                                   d.loc[gap, s.TRIM].to_numpy())
                info["displacement_source"] += f"; the displacement table for the {100 * (1 - cover):.1f} % without it"
            elif cover < 0.9:
                dev.append(f"Displacement is given for {100 * cover:.0f} % of the rows only and the vessel file has "
                           "no displacement table; rows without it are invalid.")
        return d

    # ------------------------------------------------------------------ 2 validate
    def validate(self, d: pd.DataFrame, info: dict, dev: list[str], funnel: list) -> pd.DataFrame:
        o, v = self.options, self.vessel
        under_way = (d[s.SOG] >= o.min_sog_kn) & (d[s.POWER] > 0)
        d = d[under_way.fillna(False)].copy()
        funnel.append((f"Under way: SOG at least {o.min_sog_kn:g} kn and power above 0", "screen", len(d)))

        # Draughts and displacement are static values (they hold for a voyage leg), so they
        # are required but not screened for outliers within a block.
        screened = [s.STW, s.POWER, s.SOG, s.RPM, s.HEADING, s.TRUE_WIND_SPEED, s.TRUE_WIND_DIR]
        if v.twin_screw:
            screened += [s.POWER_PORT, s.POWER_STBD, s.RPM_PORT, s.RPM_STBD]
        if _present(d, s.RUDDER):
            screened.append(s.RUDDER)
        else:
            dev.append("No rudder angle is given; the rudder steady-state check (Annex J) and the 5 deg reference "
                       "condition (6.3.2) are not applied.")
        # Depth follows the sea bed and is often blank in deep water, so it is
        # neither screened nor required here; 6.3.2 handles it.
        if _present(d, s.WATER_TEMP) and d[s.WATER_TEMP].notna().mean() > 0.9:
            screened.append(s.WATER_TEMP)
        required_extra = [s.DRAUGHT_FWD, s.DRAUGHT_AFT, s.DISPLACEMENT]

        dt = info["sampling_interval_s"]
        expected = 600.0 / dt if np.isfinite(dt) and dt > 0 else 1.0
        min_samples = max(2, int(np.ceil(o.min_block_fraction * expected)))
        info["min_samples_per_block"] = min_samples
        res = validate(d, screened, min_samples=min_samples, twin_screw=v.twin_screw, also_required=required_extra)
        p = res.points
        funnel.append(("Complete data points (no missing value)", "5.4.5", int((~p["missing"]).sum())))
        funnel.append(("No outlier by Chauvenet's criterion", "5.4.5, Annex I", int((~p["missing"] & ~p["outlier"]).sum())))
        funnel.append(("In a steady 10-min block (validated data set)", "Annex J", int(p["valid"].sum())))
        info["outliers_by_parameter"] = res.outliers_by_parameter.to_dict()
        self._blocks = res.blocks
        valid = res.valid

        if o.data_points == "blocks":
            flags = {"missing", "outlier", "steady", "valid"}
            num = [c for c in valid.columns if c not in s.ANGULAR and c not in flags and c not in (s.TIMESTAMP, s.BLOCK)
                   and pd.api.types.is_numeric_dtype(valid[c])]
            g = valid.groupby(s.BLOCK)
            out = g[num].mean()
            for c in s.ANGULAR & set(valid.columns):
                r = np.radians(valid[c])
                out[c] = np.degrees(np.arctan2(np.sin(r).groupby(valid[s.BLOCK]).mean(),
                                               np.cos(r).groupby(valid[s.BLOCK]).mean())) % 360.0
            for c in TEXT_COLUMNS:
                if c in valid.columns:
                    out[c] = g[c].first()
            out["n_samples"] = g.size()
            out = out.reset_index()
            out[s.TIMESTAMP] = out[s.BLOCK] + pd.Timedelta(minutes=5)
            dev.append("Data points are 10-min block means rather than single samples (5.4.4.4).")
            funnel.append(("Valid 10-min blocks as data points", "option", len(out)))
            return out
        return valid.drop(columns=["missing", "outlier", "steady", "valid"])

    # ------------------------------------------------------------------ 3 environment
    def environment(self, d: pd.DataFrame, info: dict, dev: list[str]) -> ReferenceLimits:
        """Say where depth, water temperature and air data come from, and adapt the
        reference conditions to the columns the data file gives."""
        limits = self.options.limits
        if _present(d, s.WATER_DEPTH):
            info["depth_source"] = "data file"
            info["depth_missing_share"] = float(d[s.WATER_DEPTH].isna().mean()) if len(d) else 0.0
        else:
            info["depth_source"] = "not given"
            limits = replace(limits, missing_depth="pass")
            dev.append("No water depth is given; the shallow water condition of 6.3.2 is not applied.")
        if _present(d, s.WATER_TEMP):
            info["water_temperature_source"] = "data file"
        else:
            info["water_temperature_source"] = "not given"
            limits = replace(limits, missing_water_temperature="pass")
            dev.append("No water temperature is given; the 2 degC condition of 6.3.2 is not applied.")
        has_air = _present(d, s.AIR_TEMP) and _present(d, s.AIR_PRESSURE)
        if has_air:
            gap = float((d[s.AIR_TEMP].isna() | d[s.AIR_PRESSURE].isna()).mean()) if len(d) else 0.0
            info["air_source"] = "data file" + (f"; ISO 19030-2 Table 1 constants for the {100 * gap:.1f} % without it"
                                                if gap > 0 else "")
        else:
            info["air_source"] = "constants of ISO 19030-2 Table 1 (15 degC, 1013.25 hPa), as prescribed when not measured"
        if limits.wave_limited:
            for col, lim in ((s.WAVE_HEIGHT, limits.max_wave_height_m), (s.SWELL_HEIGHT, limits.max_swell_height_m)):
                if lim is not None and not _present(d, col):
                    raise ValueError(f"a limit on {col} was asked for, but the data file has no {col} column")
            dev.append("An extra reference condition on wave height is applied (" + ", ".join(
                f"{n} at most {lim:g} m" for n, lim in (("significant wave height", limits.max_wave_height_m),
                                                     ("swell height", limits.max_swell_height_m)) if lim is not None)
                       + "). ISO 19030-2 has no wave criterion (6.3.2); this is a sensitivity outside the standard.")
        return limits

    # ------------------------------------------------------------------ run
    def run(self, raw: pd.DataFrame) -> Result:
        from . import __version__

        v, o = self.vessel, self.options
        if o.value not in VALUE_COLUMNS:
            raise ValueError(f"value must be one of {list(VALUE_COLUMNS)}")
        if o.data_points not in ("samples", "blocks"):
            raise ValueError("data_points must be 'samples' or 'blocks'")
        info: dict = {
            "run_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "version": __version__,
            "vessel": v.name, "value": o.value, "data_points": o.data_points,
            "columns": raw.attrs.get("columns", []), "n_files": len(raw.attrs.get("files", [])) or None,
            "first_time": raw[s.TIMESTAMP].min(), "last_time": raw[s.TIMESTAMP].max(),
        }
        dev: list[str] = []
        funnel: list[tuple[str, str, int]] = [("Rows in the data file", "5.4.4", len(raw))]

        compiled = self.compile(raw, info, dev)
        valid = self.validate(compiled, info, dev, funnel)
        limits = self.environment(valid, info, dev)
        corrected = apply_wind_correction(valid, v.wind_geometry, v.wind_coefficients, v.eta_d0, v.eta_dm)
        prepared = performance_values(corrected, v.curves)
        if v.curves.trim_tolerance is None:
            dev.append("Reference curves are chosen on displacement only; the trim tolerance of 0.2 % of LPP (4.5) "
                       "is not applied.")
        elif abs(v.curves.trim_tolerance - TRIM_TOLERANCE_LPP) > 1e-12:
            dev.append(f"Reference curves are accepted within a trim of {100 * v.curves.trim_tolerance:g} % of LPP "
                       "instead of 0.2 % (4.5).")
        if abs(v.curves.displacement_tolerance - DISPLACEMENT_TOLERANCE) > 1e-12:
            dev.append(f"Reference curves are accepted within {100 * v.curves.displacement_tolerance:g} % of their "
                       "displacement instead of 5 % (4.5); the Admiralty correction of Formula (1) carries the "
                       "difference.")
        info["wind_coefficients"] = getattr(v.wind_coefficients, "label", "")
        info["curves"] = [c.name for c in v.curves]
        mask, ref_funnel = reference_conditions(prepared, v.breadth, limits)
        if limits.max_sog_stw_difference_kn is not None:
            dev.append("An extra filter on |SOG - STW| is applied; it is not part of ISO 19030.")
        reference = prepared[mask.to_numpy()].copy()
        for r in ref_funnel.iloc[1:].itertuples(index=False):
            funnel.append((r.step, r.clause, r.remaining))
        if _present(reference, s.LOADING_CONDITION) and "curve" in reference:
            table = pd.crosstab(reference["curve"], reference[s.LOADING_CONDITION].fillna("not given"))
            info["curve_by_condition"] = {c: {k: int(n) for k, n in row.items()} for c, row in table.iterrows()}

        pv = pd.Series(reference[o.value].to_numpy(), index=pd.DatetimeIndex(reference[s.TIMESTAMP]))
        data_end = raw[s.TIMESTAMP].max().normalize() + pd.Timedelta(days=1)
        indicators = compute_indicators(pv, v.events, pd.DatetimeIndex(prepared[s.TIMESTAMP]), data_end,
                                        o.trigger_step, o.bootstrap)
        by_condition = pd.DataFrame()
        if o.by_condition and "curve" in reference and reference["curve"].nunique() > 1:
            by_condition = compute_indicators(pv, v.events, None, data_end, o.trigger_step, o.bootstrap,
                                              strata=reference["curve"].reset_index(drop=True))
        funnel_df = pd.DataFrame(funnel, columns=["step", "clause", "remaining"])
        return Result(v.name, info, funnel_df, self._blocks, prepared, reference, indicators,
                      list(dict.fromkeys(dev)), v.sources, by_condition, list(v.events))
