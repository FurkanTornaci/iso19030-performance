"""Reading a ship data file into the column names of :mod:`iso19030.schema`.

A ship's data is one table in the template format (templates/DATA_FORMAT.md):
a CSV file (``.csv`` or gzipped ``.csv.gz``) or a Parquet file, or a folder of
such files with the same columns, for example one file a year. Columns the
template does not know are kept but not used.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from . import schema as s

SUFFIXES = (".csv", ".csv.gz", ".parquet")


def utc(value: str | pd.Timestamp) -> pd.Timestamp:
    """A time stamp in UTC; naive values are taken to be UTC already."""
    ts = pd.Timestamp(value)
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")


def parse_timestamps(values: pd.Series) -> pd.Series:
    """Parse time stamps as UTC. ISO 8601 is expected; day-first stamps
    (``17/03/2026 08:57``, as a spreadsheet may save them) are also read."""
    text = values.astype("string").str.strip()
    iso = pd.to_datetime(text, format="ISO8601", errors="coerce", utc=True)
    if iso.notna().mean() > 0.9:
        return iso
    return pd.to_datetime(text, dayfirst=True, format="mixed", errors="coerce", utc=True)


def is_data_file(path: Path) -> bool:
    return path.is_file() and not path.name.startswith(".") and path.name.lower().endswith(SUFFIXES)


def read_data_file(path: str | Path) -> pd.DataFrame:
    """Read one file in the template format.

    Times become UTC, numbers become floats, ``loading_condition`` becomes lower
    case, and ``air_pressure`` is converted from hPa (the data file unit) to Pa.
    """
    path = Path(path)
    df = pd.read_parquet(path) if path.name.lower().endswith(".parquet") else pd.read_csv(path, low_memory=False)
    df.columns = [str(c).strip() for c in df.columns]
    if s.TIMESTAMP not in df.columns:
        raise ValueError(f"{path} has no '{s.TIMESTAMP}' column; see templates/DATA_FORMAT.md")
    df[s.TIMESTAMP] = parse_timestamps(df[s.TIMESTAMP])
    bad_times = int(df[s.TIMESTAMP].isna().sum())
    for c in df.columns:
        if c == s.LOADING_CONDITION:
            df[c] = df[c].astype("string").str.strip().str.lower()
        elif c not in s.TEXT and not pd.api.types.is_numeric_dtype(df[c]):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if s.AIR_PRESSURE in df:
        typical = df[s.AIR_PRESSURE].median()
        if typical > 2000:
            raise ValueError(f"{path}: air_pressure looks like Pa (median {typical:.0f}); give it in hPa, "
                             "for example 1013.2")
        df[s.AIR_PRESSURE] = df[s.AIR_PRESSURE] * 100.0
    df = df.dropna(subset=[s.TIMESTAMP])
    df.attrs["bad_times"] = bad_times
    return df


def data_files(paths: str | Path | Iterable[str | Path]) -> list[Path]:
    """The data files named, or found (recursively) in the folders named."""
    if isinstance(paths, (str, Path)):
        paths = [paths]
    paths = [Path(p) for p in paths]
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if is_data_file(f))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(f"no file or folder {p}")
    if not files:
        raise FileNotFoundError(f"no CSV or Parquet files in {[str(p) for p in paths]}")
    return files


def load_data(
    paths: str | Path | Iterable[str | Path],
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Read the ship's data file(s) and join them into one table sorted by time.

    Exact duplicate rows, as where two exports overlap, are dropped.
    """
    files = data_files(paths)
    frames = [read_data_file(f) for f in files]
    bad = sum(f.attrs.get("bad_times", 0) for f in frames)
    for f in frames:
        f.attrs = {}
    df = pd.concat(frames, ignore_index=True)
    if start is not None:
        df = df[df[s.TIMESTAMP] >= utc(start)]
    if end is not None:
        df = df[df[s.TIMESTAMP] < utc(end)]
    df = df.sort_values(s.TIMESTAMP, kind="stable").drop_duplicates().reset_index(drop=True)
    df.attrs["files"] = [str(f) for f in files]
    df.attrs["bad_times"] = bad
    df.attrs["columns"] = [c for c in df.columns if c != s.TIMESTAMP and df[c].notna().any()]
    return df


def sampling_interval_seconds(timestamps: pd.Series) -> float:
    """Median spacing of distinct time stamps, in seconds."""
    t = np.sort(pd.Series(timestamps).dropna().unique())
    if len(t) < 2:
        return float("nan")
    return float(np.median(np.diff(t).astype("timedelta64[ms]").astype(float)) / 1000.0)
