"""Command line: ``iso19030 vessels``, ``new``, ``check``, ``run`` and ``ittc``.

    iso19030 vessels                       the ships in vessels/ and whether their data file is in data/
    iso19030 new my_ship                   start vessels/my_ship.yaml from the template
    iso19030 check example_tanker          what the data file holds, column by column, against the template
    iso19030 run example_tanker            the whole method; tables, figures and report in out/example_tanker/
    iso19030 run my.yaml my.csv --out x    the same with explicit paths
    iso19030 ittc                          the ITTC wind coefficient categories for the vessel file

A ship is named by its id (the name of vessels/<id>.yaml) or by the path of a
vessel file. Without a data path the data file is data/<id>.csv, .csv.gz or
.parquet, or the folder data/<id>/.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import pandas as pd

from . import registry
from . import schema as s
from .config import Vessel
from .io import load_data, sampling_interval_seconds
from .pipeline import Options, Pipeline
from .reference import ReferenceLimits
from .wind import ittc_table


def _short(path: Path, root: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def _resolve(args) -> Vessel:
    """Fill in the vessel file, the data path and, for a run, the output folder where they were not given."""
    try:
        args.vessel = registry.find_vessel(args.vessel)
    except FileNotFoundError as exc:
        raise SystemExit(str(exc)) from None
    name = registry.vessel_id(args.vessel)
    if not args.data:
        found = registry.data_path(name)
        if found is None:
            raise SystemExit(f"no data file for '{name}': save it as {registry.home() / registry.DATA / name}.csv "
                             "(see templates/DATA_FORMAT.md), or give its path after the ship")
        args.data = [found]
    if hasattr(args, "out") and args.out is None:
        args.out = registry.home() / "out" / name
    print(f"vessel file {args.vessel}\ndata        {', '.join(map(str, args.data))}", flush=True)
    return Vessel.from_yaml(args.vessel)


def cmd_vessels(args) -> int:
    root = registry.home()
    files = registry.vessel_files(root)
    if not files:
        print(f"no vessel files in {root / registry.VESSELS}; start one with `iso19030 new <ship id>`")
        return 1
    rows = []
    for name, path in files.items():
        try:
            label = Vessel.from_yaml(path).name
        except Exception as exc:  # one broken file should not hide the others
            label = f"CANNOT BE READ: {exc}"
        data = registry.data_path(name, root)
        rows.append((name, label, _short(path, root),
                     _short(data, root) if data else f"none; save it as data/{name}.csv"))
    head = ("id", "name", "vessel file", "data")
    widths = [max(len(r[i]) for r in rows + [head]) for i in range(3)]
    for r in [head, *rows]:
        print(f"{r[0]:<{widths[0]}}  {r[1]:<{widths[1]}}  {r[2]:<{widths[2]}}  {r[3]}")
    return 0


def cmd_new(args) -> int:
    root = registry.home()
    template = next((p for p in (root / "templates" / "vessel_template.yaml",
                                 registry._CHECKOUT / "templates" / "vessel_template.yaml") if p.is_file()), None)
    if template is None:
        raise SystemExit("templates/vessel_template.yaml is not here; run this from the repository folder")
    name = args.id.lower()
    target = root / registry.VESSELS / f"{name}.yaml"
    if target.exists():
        raise SystemExit(f"{target} exists already")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template, target)
    print(f"wrote {_short(target, root)}: fill in the values marked REQUIRED.\n"
          f"Then save the ship's data as data/{name}.csv in the format of templates/ship_data_template.csv "
          f"(templates/DATA_FORMAT.md), and run `iso19030 check {name}`.")
    return 0


def cmd_check(args) -> int:
    vessel = _resolve(args)
    raw = load_data(args.data, args.start, args.end)
    if raw.empty:
        raise SystemExit("the data file has no rows in that period")
    dt = sampling_interval_seconds(raw[s.TIMESTAMP])
    print(f"\n{vessel.name}: {len(raw):,} rows, {raw[s.TIMESTAMP].min():%Y-%m-%d %H:%M} to "
          f"{raw[s.TIMESTAMP].max():%Y-%m-%d %H:%M} UTC")
    print(f"median sampling interval {dt:.0f} s "
          f"({'meets' if dt <= 15 else 'exceeds'} the 15 s of ISO 19030-2 Table 2"
          f"{'' if dt <= 15 else '; the run goes ahead and lists it as a deviation'})")
    if raw.attrs.get("bad_times"):
        print(f"{raw.attrs['bad_times']:,} rows had a time stamp that could not be read and were dropped")

    problems = []
    print(f"\n{'column':<26} {'unit':<6} {'need':<12} {'filled':>7}  meaning")
    for c in s.DATA_COLUMNS:
        filled = 100 * raw[c.name].notna().mean() if c.name in raw else 0.0
        mark = f"{filled:6.1f}%" if c.name in raw and filled > 0 else "  ---- "
        print(f"{c.name:<26} {c.unit:<6} {c.need:<12} {mark}  {c.meaning}")
        if c.need == s.REQUIRED and filled == 0 and c.name != s.TIMESTAMP:
            if c.name == s.DISPLACEMENT and vessel.displacement_table is not None:
                continue
            problems.append(f"{c.name} is required ({c.used_for})")

    def has(col: str) -> bool:
        return col in raw and raw[col].notna().any()

    if not (has(s.POWER) or (has(s.TORQUE) and has(s.RPM))):
        problems.append("give delivered_power, or shaft_torque with shaft_rpm")
    if not ((has(s.REL_WIND_SPEED) and has(s.REL_WIND_DIR)) or (has(s.TRUE_WIND_SPEED) and has(s.TRUE_WIND_DIR))):
        problems.append("give relative wind speed and direction (or true wind speed and direction)")
    known = set(s.TEMPLATE_COLUMNS) | {s.POWER_PORT, s.POWER_STBD, s.RPM_PORT, s.RPM_STBD, s.TORQUE_PORT,
                                        s.TORQUE_STBD, s.IN_ICE}
    extra = [c for c in raw.columns if c not in known]
    if extra:
        print(f"\nnot used (not in the template): {', '.join(extra)}")
    if s.LOADING_CONDITION in raw:
        counts = raw[s.LOADING_CONDITION].fillna("not given").value_counts()
        print("\nloading_condition: " + ", ".join(f"{k} {100 * n / len(raw):.0f} %" for k, n in counts.items()))
    print("\nreference curves in the vessel file: "
          + ", ".join(f"{c.name} ({c.displacement:,.0f} t, trim {c.trim:+.2f} m)" for c in vessel.curves))
    if problems:
        print("\nTHE RUN CANNOT START:\n  - " + "\n  - ".join(problems))
        return 1
    print(f"\nready: `iso19030 run {registry.vessel_id(args.vessel)}`")
    return 0


def cmd_run(args) -> int:
    vessel = _resolve(args)
    if args.displacement_tolerance is not None:
        vessel.curves.displacement_tolerance = args.displacement_tolerance
    if args.trim_tolerance is not None:
        vessel.curves.trim_tolerance = None if args.trim_tolerance.lower() == "none" else float(args.trim_tolerance)
    raw = load_data(args.data, args.start, args.end)
    if raw.empty:
        raise SystemExit("the data file has no rows in that period")
    print(f"{vessel.name}: {len(raw):,} rows", flush=True)
    options = Options(
        limits=ReferenceLimits(missing_depth=args.missing_depth, missing_water_temperature=args.missing_water_temperature,
                               max_wave_height_m=args.max_wave_height, max_swell_height_m=args.max_swell_height),
        data_points=args.data_points, value=args.value, bootstrap=args.bootstrap,
        wind_source=args.wind_source, displacement_source=args.displacement_source,
    )
    try:
        result = Pipeline(vessel, options).run(raw)
    except ValueError as exc:
        raise SystemExit(f"cannot run: {exc}") from None
    out = result.save(args.out, figures=not args.no_figures)
    print("\n" + result.funnel.to_string(index=False))
    if not result.indicators.empty:
        cols = ["indicator", "event", "value_pp", "ci_low", "ci_high", "n_ref", "n_eval"]
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print("\n" + result.indicators[cols].to_string(index=False, float_format=lambda x: f"{x:+.2f}"))
    print(f"\nwrote {out}: open report.html for the figures and tables")
    return 0


def cmd_ittc(args) -> int:
    t = ittc_table()
    print(t[["ship_type", "loading_condition", "other_details"]].drop_duplicates().to_string(index=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="iso19030", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("vessel", help="ship id (see `iso19030 vessels`) or a vessel YAML file")
        sp.add_argument("data", nargs="*", type=Path, help="data file(s) or folder (default: data/<id>.*)")
        sp.add_argument("--start", help="first UTC time to read, e.g. 2023-03-01")
        sp.add_argument("--end", help="UTC time to stop before")

    v = sub.add_parser("vessels", help="list the ships and their data files")
    v.set_defaults(func=cmd_vessels)
    n = sub.add_parser("new", help="start a vessel file from the template")
    n.add_argument("id", help="ship id: the vessel file becomes vessels/<id>.yaml and the data data/<id>.csv")
    n.set_defaults(func=cmd_new)
    c = sub.add_parser("check", help="check a ship's data file against the template")
    common(c)
    c.set_defaults(func=cmd_check)
    r = sub.add_parser("run", help="run the method and write tables, figures and a report")
    common(r)
    r.add_argument("--out", type=Path, help="output folder (default: out/<id>/)")
    r.add_argument("--value", choices=["speed_loss", "power_increase"], default="speed_loss",
                   help="performance value: speed loss (5.4.7, default) or power increase (Annex K)")
    r.add_argument("--data-points", choices=["samples", "blocks"], default="samples",
                   help="one data point per sample (default) or per valid 10-min block")
    r.add_argument("--wind-source", choices=["auto", "relative", "true"], default="auto")
    r.add_argument("--displacement-source", choices=["auto", "table", "file"], default="auto")
    r.add_argument("--missing-depth", choices=["fail", "pass"], default="fail",
                   help="rows with a blank water_depth: fail (default) or pass, as NOTE 1 of 6.3.2 allows "
                        "beyond the echo sounder's range")
    r.add_argument("--missing-water-temperature", choices=["fail", "pass"], default="fail")
    r.add_argument("--max-wave-height", type=float, default=None, metavar="M",
                   help="extra limit on wave_height (outside ISO 19030; listed as a deviation)")
    r.add_argument("--max-swell-height", type=float, default=None, metavar="M",
                   help="extra limit on swell_wave_height (outside ISO 19030)")
    r.add_argument("--bootstrap", type=int, default=200, help="day-block bootstrap draws for the 95 %% interval")
    r.add_argument("--displacement-tolerance", type=float, help="fraction of the curve displacement (ISO: 0.05)")
    r.add_argument("--trim-tolerance", help="trim tolerance as a fraction of LPP (ISO: 0.002), or 'none'")
    r.add_argument("--no-figures", action="store_true", help="skip the PNG figures")
    r.set_defaults(func=cmd_run)
    i = sub.add_parser("ittc", help="list the ITTC wind coefficient categories")
    i.set_defaults(func=cmd_ittc)

    args = p.parse_args(argv)
    return int(args.func(args) or 0)
