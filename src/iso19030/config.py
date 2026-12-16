"""Ship configuration: everything about one ship that the pipeline needs.

A configuration is a YAML file in ``vessels/``; ``templates/vessel_template.yaml``
lists every key with its unit and where the value comes from. Relative file
paths in it are read relative to the YAML file.

Sister ships share most values. A ship file can start with
``extends: _class.yaml``: the class file is read first, and the ship file then
replaces or adds single values inside each section (``events``, ``name``, ...). A nested block, such as the ``curves`` list or the wind
``coefficients``, is replaced whole when the ship file gives it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from .curves import DisplacementTable, ReferenceCurves, SpeedPowerCurve
from .wind import Coefficients, DraughtInterpolatedCoefficients, WindCoefficients, WindGeometry

DRY_DOCK = "dry_dock"


@dataclass(frozen=True)
class Event:
    """A dry docking or maintenance event. ``start`` and ``end`` bound the time the
    ship was out of service; for a one-day hull cleaning they are the same day."""

    kind: str
    start: pd.Timestamp
    end: pd.Timestamp
    label: str = ""

    @property
    def is_dry_dock(self) -> bool:
        return self.kind == DRY_DOCK


@dataclass
class Vessel:
    name: str
    lpp: float
    breadth: float
    design_draught: float
    wind_geometry: WindGeometry
    wind_coefficients: Coefficients
    curves: ReferenceCurves
    displacement_table: DisplacementTable | None = None
    twin_screw: bool = False
    eta_d0: float = 0.7
    eta_dm: float = 0.7
    events: list[Event] = field(default_factory=list)
    sources: dict[str, str] = field(default_factory=dict)

    @property
    def dry_dockings(self) -> list[Event]:
        return sorted((e for e in self.events if e.is_dry_dock), key=lambda e: e.end)

    @property
    def maintenance_events(self) -> list[Event]:
        return sorted((e for e in self.events if not e.is_dry_dock), key=lambda e: e.start)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Vessel":
        path = Path(path)
        return cls.from_dict(load_vessel_file(path), base=path.parent)

    @classmethod
    def from_dict(cls, d: dict[str, Any], base: Path | None = None) -> "Vessel":
        base = base or Path.cwd()
        part = d["particulars"]
        lpp, breadth, t_design = float(part["lpp_m"]), float(part["breadth_m"]), float(part["design_draught_m"])

        w = d["wind"]
        if "anemometer_height_above_waterline_m" in w:
            za_ref = float(w["anemometer_height_above_waterline_m"])
        else:
            za_ref = float(w["anemometer_height_above_keel_m"]) - t_design
        geometry = WindGeometry(float(w["transverse_area_m2"]), breadth, t_design, za_ref,
                                float(w.get("reference_height_m", 10.0)))
        coefficients = _coefficients(w["coefficients"], base)

        table = None
        disp_cfg = d.get("displacement") or {}
        if disp_cfg.get("table"):
            table = DisplacementTable.from_csv(_path(disp_cfg["table"], base))

        spc = d["speed_power_curves"]
        curves = []
        for c in spc["curves"]:
            f, a = float(c["draught_fwd_m"]), float(c["draught_aft_m"])
            trim, tm = a - f, (a + f) / 2.0
            disp = c.get("displacement_t")
            if disp is None:
                if table is None:
                    raise ValueError(f"curve {c['name']}: give displacement_t or a displacement table")
                disp = float(table(tm, trim)[0])
            if "polynomial" in c:
                curves.append(SpeedPowerCurve.from_polynomial(
                    c["name"], c["polynomial"], tuple(c["speed_range_kn"]), float(disp), trim, tm,
                    source=c.get("source", "")))
            else:
                curves.append(SpeedPowerCurve(c["name"], c["speed_kn"], c["power_kw"], float(disp), trim, tm,
                                              c.get("method", "pchip"), c.get("source", "")))
        reference = ReferenceCurves(curves, lpp, float(spc.get("displacement_tolerance", 0.05)),
                                    spc.get("trim_tolerance_lpp", 0.002))

        events = []
        for e in d.get("events") or []:
            start = pd.Timestamp(e["start"], tz="UTC")
            end = pd.Timestamp(e.get("end", e["start"]), tz="UTC")
            events.append(Event(e["kind"], start, end, e.get("label", "")))

        eff = d.get("propulsive_efficiency") or {}
        return cls(
            name=d["name"], lpp=lpp, breadth=breadth, design_draught=t_design,
            wind_geometry=geometry, wind_coefficients=coefficients, curves=reference,
            displacement_table=table, twin_screw=bool(part.get("twin_screw", False)),
            eta_d0=float(eff.get("calm", 0.7)), eta_dm=float(eff.get("voyage", eff.get("calm", 0.7))),
            events=events, sources=d.get("sources") or {},
        )


def _path(p: str, base: Path) -> Path:
    q = Path(p).expanduser()
    return q if q.is_absolute() else base / q


def load_vessel_file(path: str | Path, _seen: tuple[Path, ...] = ()) -> dict[str, Any]:
    """Read a vessel file as a dictionary, following ``extends``.

    The file named by ``extends`` (relative to this file) is read first. Each
    top-level section of this file is then laid over it key by key; a key whose
    value is itself a block or a list replaces the inherited one whole. File
    paths are made absolute, so a class file may sit in another folder.
    """
    path = Path(path).resolve()
    if path in _seen:
        raise ValueError(f"vessel files extend each other in a loop: {' -> '.join(map(str, (*_seen, path)))}")
    with open(path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a vessel file: it must hold named sections")
    table = (data.get("displacement") or {}).get("table")
    if table:
        data["displacement"]["table"] = str(_path(table, path.parent))
    coefficients = (data.get("wind") or {}).get("coefficients") or {}
    if coefficients.get("path"):
        coefficients["path"] = str(_path(coefficients["path"], path.parent))
    parent = data.pop("extends", None)
    if parent is None:
        return data
    merged = load_vessel_file(_path(parent, path.parent), (*_seen, path))
    for key, value in data.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        else:
            merged[key] = value
    return merged


def _coefficients(cfg: dict[str, Any], base: Path) -> Coefficients:
    src = cfg.get("source", "ittc")
    if src == "csv":
        return WindCoefficients.from_csv(_path(cfg["path"], base), cfg.get("convention", "iso"))
    if src == "ittc":
        if "low" in cfg and "high" in cfg:
            lo, hi = cfg["low"], cfg["high"]
            return DraughtInterpolatedCoefficients(
                float(lo["draught_m"]), WindCoefficients.from_ittc(cfg["ship_type"], lo["loading_condition"], lo["other_details"]),
                float(hi["draught_m"]), WindCoefficients.from_ittc(cfg["ship_type"], hi["loading_condition"], hi["other_details"]))
        return WindCoefficients.from_ittc(cfg["ship_type"], cfg["loading_condition"], cfg["other_details"])
    raise ValueError("wind coefficient source must be 'ittc' or 'csv'")
