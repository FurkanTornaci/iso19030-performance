"""Where a run finds a ship's files: the vessels folder and the data folder.

A working folder (this repository, or any folder set up the same way) holds::

    vessels/example_tanker.yaml    the vessel file: particulars, wind, speed-power curves, events
    data/example_tanker.csv.gz     the ship data file: one row per sample (templates/DATA_FORMAT.md)

The ship id is the vessel file's name without ``.yaml``. With this layout
``iso19030 run example_tanker`` needs no paths, and the results go to
``out/example_tanker/``. The data may also be a folder ``data/<id>/`` holding
several files with the same columns (for example one a year).

The working folder is the folder named by the environment variable
``ISO19030_HOME``, else the current folder if it has a ``vessels`` folder,
else the repository the package was installed from.
"""

from __future__ import annotations

import os
from pathlib import Path

from .io import SUFFIXES, is_data_file

VESSELS = "vessels"
DATA = "data"
_CHECKOUT = Path(__file__).resolve().parents[2]


def home() -> Path:
    """The working folder that holds ``vessels/`` and ``data/``."""
    env = os.environ.get("ISO19030_HOME")
    if env:
        return Path(env).expanduser()
    for folder in (Path.cwd(), _CHECKOUT):
        if (folder / VESSELS).is_dir():
            return folder
    return Path.cwd()


def vessel_files(root: Path | None = None) -> dict[str, Path]:
    """Every ship: ``{id: vessel file}``. Files starting with an underscore are shared parts, not ships."""
    root = home() if root is None else Path(root)
    found: dict[str, Path] = {}
    for f in sorted((root / VESSELS).rglob("*.y*ml")):
        if f.name.startswith(("_", ".")) or f.suffix.lower() not in {".yaml", ".yml"}:
            continue
        key = f.stem.lower()
        if key in found:
            raise ValueError(f"two vessel files share the id '{key}': {found[key]} and {f}")
        found[key] = f
    return found


def find_vessel(name: str | Path, root: Path | None = None) -> Path:
    """The vessel file for a ship id (``example_tanker``) or a path to a YAML file."""
    p = Path(name).expanduser()
    if p.is_file():
        return p
    files = vessel_files(root)
    key = str(name).lower()
    if key in files:
        return files[key]
    known = ", ".join(files) or "none"
    raise FileNotFoundError(
        f"no vessel '{name}': it is not a file, and {(home() if root is None else Path(root)) / VESSELS} has no "
        f"{key}.yaml (ships found: {known}). Copy templates/vessel_template.yaml to vessels/{key}.yaml.")


def vessel_id(path: str | Path) -> str:
    """The ship id of a vessel file: its name without the extension, lower case."""
    return Path(path).stem.lower()


def data_path(name: str, root: Path | None = None) -> Path | None:
    """The ship's data: ``data/<id>.csv``, ``.csv.gz`` or ``.parquet``, or a folder ``data/<id>/`` (any letter case).

    None when there is none.
    """
    base = (home() if root is None else Path(root)) / DATA
    if not base.is_dir():
        return None
    key = name.lower()
    for f in sorted(base.iterdir()):
        stem = f.name.lower()
        for suffix in SUFFIXES:
            if stem.endswith(suffix):
                stem = stem[: -len(suffix)]
                break
        if stem != key:
            continue
        if f.is_dir() or is_data_file(f):
            return f
    return None
