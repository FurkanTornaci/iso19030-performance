"""Data filtering and validation, ISO 19030-2 clause 5.4.5 with Annexes I and J.

The data set is split into consecutive, non-overlapping 10-min blocks. Within
each block:

1. a data point with any required parameter missing is invalid (5.4.5);
2. Chauvenet's criterion marks outliers for every parameter (Annex I), and a
   data point with an outlier in any parameter is invalid;
3. the standard error of the mean of shaft rpm, speed through water, speed
   over ground and rudder angle is compared with the Annex J limits, and the
   whole block is invalid if any limit is exceeded; twin-screw ships also need
   balanced shafts (Annex J b).

The standard error of the mean follows Formula (I.5), sigma = sqrt(mean(delta^2)).
Angles use the circular mean (I.2) and the shortest angular difference (I.4).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.special import erfc

from . import schema as s
from .constants import BLOCK_LENGTH, CHAUVENET_LIMIT, STEADY_STATE_LIMITS, TWIN_SCREW_POWER_LIMIT, TWIN_SCREW_RPM_LIMIT


@dataclass
class ValidationResult:
    points: pd.DataFrame          # every input row with block, missing, outlier, steady and valid flags
    blocks: pd.DataFrame          # one row per block: n, mean, sigma, min, max per parameter, steady flag
    outliers_by_parameter: pd.Series

    @property
    def valid(self) -> pd.DataFrame:
        return self.points[self.points["valid"]].copy()


def _circular_mean(values: pd.Series, keys: pd.Series) -> pd.Series:
    rad = np.radians(values)
    sin_m = np.sin(rad).groupby(keys).transform("mean")
    cos_m = np.cos(rad).groupby(keys).transform("mean")
    return np.degrees(np.arctan2(sin_m, cos_m)) % 360.0


def _deviation(values: pd.Series, keys: pd.Series, angular: bool) -> pd.Series:
    """Delta_i of Formula (I.3) or (I.4) about the block mean."""
    if angular:
        r = np.mod(values - _circular_mean(values, keys), 360.0)
        return pd.Series(np.where(r > 180.0, 360.0 - r, r), index=values.index)
    return (values - values.groupby(keys).transform("mean")).abs()


def chauvenet_outliers(values: pd.Series, keys: pd.Series, angular: bool = False) -> pd.Series:
    """True where a value fails Chauvenet's criterion within its block, Formulae (I.6) and (I.7).

    A block whose values are all equal has sigma = 0 and no outliers.
    """
    delta = _deviation(values, keys, angular)
    sigma = np.sqrt((delta**2).groupby(keys).transform("mean"))
    n = values.groupby(keys).transform("size")
    with np.errstate(divide="ignore", invalid="ignore"):
        prob = erfc(delta / (sigma * np.sqrt(2.0)))
    return pd.Series(np.where(sigma > 0, prob * n < CHAUVENET_LIMIT, False), index=values.index)


def block_statistics(points: pd.DataFrame, parameters: list[str]) -> pd.DataFrame:
    """Mean, standard error of the mean (I.5), minimum and maximum per block and parameter."""
    keys = points[s.BLOCK]
    out = {"n": points.groupby(keys).size()}
    for p in parameters:
        angular = p in s.ANGULAR
        x = points[p]
        if angular:
            rad = np.radians(x)
            mean = np.degrees(np.arctan2(np.sin(rad).groupby(keys).mean(), np.cos(rad).groupby(keys).mean())) % 360.0
        else:
            mean = x.groupby(keys).mean()
        delta = _deviation(x, keys, angular)
        out[f"{p}_mean"] = mean
        out[f"{p}_sigma"] = np.sqrt((delta**2).groupby(keys).mean())
        out[f"{p}_min"] = x.groupby(keys).min()
        out[f"{p}_max"] = x.groupby(keys).max()
    return pd.DataFrame(out)


def validate(
    df: pd.DataFrame,
    parameters: list[str],
    min_samples: int = 1,
    steady_limits: dict[str, float] | None = None,
    twin_screw: bool = False,
    block_length: str = BLOCK_LENGTH,
    also_required: list[str] | tuple[str, ...] = (),
) -> ValidationResult:
    """Mark missing values, outliers and unsteady blocks; see the module docstring.

    parameters: the measured parameters every data point must carry. Each is
        screened with Chauvenet's criterion.
    also_required: parameters that must be present but are not screened, such
        as position, which follows the track rather than scattering about a mean.
    min_samples: the fewest valid data points a block must keep. The standard
        sets no minimum; a block of one or two points has no meaningful
        standard error, so the pipeline asks for half the expected count.
    steady_limits: Annex J limits; parameters absent from the data are skipped.
    """
    steady_limits = STEADY_STATE_LIMITS if steady_limits is None else steady_limits
    d = df.copy()
    d[s.BLOCK] = d[s.TIMESTAMP].dt.floor(block_length)
    d["missing"] = d[list(parameters) + list(also_required)].isna().any(axis=1)

    ok = ~d["missing"]
    keys = d.loc[ok, s.BLOCK]
    outlier = pd.Series(False, index=d.index)
    by_param = {}
    for p in parameters:
        flag = chauvenet_outliers(d.loc[ok, p], keys, angular=p in s.ANGULAR)
        by_param[p] = int(flag.sum())
        outlier.loc[flag.index] |= flag.to_numpy()
    d["outlier"] = outlier

    good = d[ok & ~outlier]
    blocks = block_statistics(good, parameters)
    steady = blocks["n"] >= min_samples
    for p, limit in steady_limits.items():
        if f"{p}_sigma" in blocks:
            steady &= blocks[f"{p}_sigma"] <= limit
    if twin_screw:
        pp, ps = blocks[f"{s.POWER_PORT}_mean"], blocks[f"{s.POWER_STBD}_mean"]
        rp, rs = blocks[f"{s.RPM_PORT}_mean"], blocks[f"{s.RPM_STBD}_mean"]
        steady &= (pp - ps).abs() / ((pp + ps) / 2.0) < TWIN_SCREW_POWER_LIMIT
        steady &= (rp - rs).abs() / ((rp + rs) / 2.0) < TWIN_SCREW_RPM_LIMIT
    blocks["steady"] = steady
    d["steady"] = d[s.BLOCK].map(steady).fillna(False).astype(bool)
    d["valid"] = ok & ~outlier & d["steady"]
    return ValidationResult(points=d, blocks=blocks.reset_index(), outliers_by_parameter=pd.Series(by_param, dtype=int))
