"""Speed-power reference curves and displacement tables (ISO 19030-2, 4.5).

A reference curve holds delivered power against speed through water for one
loading condition, defined by its displacement and trim. Curves are used only
inside the speed and power range they cover; outside it they return NaN, and
the reference conditions (6.3.2) then exclude the data point.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Sequence

import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator, RegularGridInterpolator
from scipy.optimize import curve_fit

from .constants import DISPLACEMENT_TOLERANCE, TRIM_TOLERANCE_LPP


class SpeedPowerCurve:
    """Delivered power (kW) against speed through water (kn) for one condition.

    method:
        ``"pchip"``: monotone piecewise-cubic through the points (default);
        ``"power_law"``: least-squares fit of P = a V^b (an Admiralty-type
        power law);
        ``"polynomial"``: the polynomial given as ``polynomial`` (highest
        power first), as in a fitted speed-power workbook.

    ``speed`` is the exact inverse of ``power``, so the speed loss (PV) and the
    power increase (PPV) are read from one and the same curve.
    """

    def __init__(
        self,
        name: str,
        speed_kn: Sequence[float],
        power_kw: Sequence[float],
        displacement: float,
        trim: float = 0.0,
        mean_draught: float | None = None,
        method: str = "pchip",
        source: str = "",
        polynomial: Sequence[float] | None = None,
    ):
        v = np.asarray(speed_kn, float)
        p = np.asarray(power_kw, float)
        keep = np.isfinite(v) & np.isfinite(p)
        order = np.argsort(v[keep])
        self.speed_points, self.power_points = v[keep][order], p[keep][order]
        if len(self.speed_points) < 3:
            raise ValueError(f"curve '{name}' needs at least three speed-power points")
        if np.any(np.diff(self.power_points) <= 0):
            raise ValueError(f"curve '{name}': power must rise with speed")
        self.name, self.displacement, self.trim, self.mean_draught = name, float(displacement), float(trim), mean_draught
        self.method, self.source = method, source
        if method == "pchip":
            self._p_of_v = PchipInterpolator(self.speed_points, self.power_points, extrapolate=False)
        elif method == "power_law":
            b0, la0 = np.polyfit(np.log(self.speed_points), np.log(self.power_points), 1)
            (a, b), _ = curve_fit(lambda x, a, b: a * x**b, self.speed_points, self.power_points, p0=(np.exp(la0), b0))
            self.coefficients = (float(a), float(b))
            self._p_of_v = lambda x: a * np.asarray(x, float) ** b
        elif method == "polynomial":
            if polynomial is None:
                raise ValueError(f"curve '{name}': method 'polynomial' needs the coefficients")
            self.coefficients = tuple(float(c) for c in polynomial)
            self._p_of_v = lambda x: np.polyval(self.coefficients, np.asarray(x, float))
            dense = np.linspace(self.speed_points[0], self.speed_points[-1], 501)
            if np.any(np.diff(self._p_of_v(dense)) <= 0):
                raise ValueError(f"curve '{name}': the polynomial does not rise with speed over its range")
        else:
            raise ValueError("method must be 'pchip', 'power_law' or 'polynomial'")
        self.v_min, self.v_max = float(self.speed_points[0]), float(self.speed_points[-1])
        self.p_min = float(self._p_of_v(self.v_min))
        self.p_max = float(self._p_of_v(self.v_max))

    def power(self, speed_kn) -> np.ndarray:
        """Delivered power at a speed through water; NaN outside the curve's speed range."""
        v = np.asarray(speed_kn, float)
        inside = (v >= self.v_min) & (v <= self.v_max)
        with np.errstate(invalid="ignore"):
            return np.where(inside, self._p_of_v(np.where(inside, v, self.v_min)), np.nan)

    def speed(self, power_kw) -> np.ndarray:
        """Speed through water at a delivered power; NaN outside the curve's power range.
        Found by bisection on ``power``, which rises monotonically with speed."""
        p = np.asarray(power_kw, float)
        inside = (p >= self.p_min) & (p <= self.p_max)
        target = np.where(inside, p, self.p_min)
        lo = np.full(target.shape, self.v_min)
        hi = np.full(target.shape, self.v_max)
        for _ in range(60):                       # interval below 1e-16 of the speed range
            mid = 0.5 * (lo + hi)
            below = self._p_of_v(mid) < target
            lo = np.where(below, mid, lo)
            hi = np.where(below, hi, mid)
        return np.where(inside, 0.5 * (lo + hi), np.nan)

    @classmethod
    def from_polynomial(
        cls, name: str, coefficients: Sequence[float], speed_range: tuple[float, float], displacement: float,
        trim: float = 0.0, mean_draught: float | None = None, step: float = 0.5, source: str = "",
    ) -> "SpeedPowerCurve":
        """A curve from a polynomial P(V), highest power first, valid over a speed range."""
        v = np.arange(speed_range[0], speed_range[1] + step / 2, step)
        return cls(name, v, np.polyval(coefficients, v), displacement, trim, mean_draught, "polynomial", source,
                   polynomial=coefficients)

    def __repr__(self) -> str:
        return (f"SpeedPowerCurve({self.name!r}, {self.v_min:g}-{self.v_max:g} kn, "
                f"{self.p_min:.0f}-{self.p_max:.0f} kW, displacement {self.displacement:.0f} t, trim {self.trim:+.2f} m)")


class ReferenceCurves:
    """The set of reference curves for one ship and the rule that picks one (4.5).

    A data point uses the curve with the displacement closest to its own among
    the curves within the displacement tolerance (5 %) and the trim tolerance
    (0.2 % of LPP). Points with no such curve get index -1. Set
    ``trim_tolerance=None`` to drop the trim test; that is a deviation from the
    standard and is reported as such.
    """

    def __init__(self, curves: Sequence[SpeedPowerCurve], lpp: float,
                 displacement_tolerance: float = DISPLACEMENT_TOLERANCE,
                 trim_tolerance: float | None = TRIM_TOLERANCE_LPP):
        if not curves:
            raise ValueError("at least one reference curve is needed")
        self.curves = list(curves)
        self.lpp = float(lpp)
        self.displacement_tolerance = displacement_tolerance
        self.trim_tolerance = trim_tolerance

    def __iter__(self):
        return iter(self.curves)

    def __len__(self) -> int:
        return len(self.curves)

    def select(self, displacement, trim) -> np.ndarray:
        d = np.asarray(displacement, float)[:, None]
        t = np.asarray(trim, float)[:, None]
        cd = np.array([c.displacement for c in self.curves])[None, :]
        ct = np.array([c.trim for c in self.curves])[None, :]
        with np.errstate(invalid="ignore"):
            rel = np.abs(d / cd - 1.0)
            ok = rel <= self.displacement_tolerance
            if self.trim_tolerance is not None:
                ok &= np.abs(t - ct) <= self.trim_tolerance * self.lpp
        score = np.where(ok, rel, np.inf)
        idx = np.argmin(score, axis=1)
        return np.where(np.isfinite(score[np.arange(len(idx)), idx]), idx, -1)


class DisplacementTable:
    """Displacement (t) from mean draught (m) and trim (m), interpolated linearly
    on the hydrostatic grid; NaN outside it."""

    def __init__(self, draughts: Sequence[float], trims: Sequence[float], displacement: np.ndarray):
        self.draughts = np.asarray(draughts, float)
        self.trims = np.asarray(trims, float)
        grid = np.asarray(displacement, float)
        if len(self.trims) == 1:   # a table for even keel only
            self._f = lambda tm, tr: np.interp(tm, self.draughts, grid[:, 0], left=np.nan, right=np.nan)
        else:
            rgi = RegularGridInterpolator((self.draughts, self.trims), grid, bounds_error=False, fill_value=np.nan)
            self._f = lambda tm, tr: rgi(np.column_stack([tm, tr]))

    def __call__(self, mean_draught, trim) -> np.ndarray:
        tm = np.atleast_1d(np.asarray(mean_draught, float))
        tr = np.atleast_1d(np.asarray(trim, float)) * np.ones_like(tm)
        return self._f(tm, tr)

    @classmethod
    def from_csv(cls, path: str | Path) -> "DisplacementTable":
        """CSV with mean draught in the first column and one column per trim value,
        whose header is the trim in metres (positive by the stern)."""
        t = pd.read_csv(path, index_col=0)
        return cls(t.index.to_numpy(float), t.columns.astype(float).to_numpy(), t.to_numpy(float))


DisplacementFunction = Callable[[np.ndarray, np.ndarray], np.ndarray]
