"""Performance values, ISO 19030-2 clause 5.4.7 and Annex K.

Speed loss (PV), Formula (4):
    V_d = 100 (V_m - V_e) / V_e
where V_e is read from the reference curve at the corrected delivered power
and moved to the measured displacement with the Admiralty relation of
Formula (1): V_e = V_curve(P_corr) (Delta_ref / Delta_m)^(2/9).

Power increase (PPV), Annex K, Formula (K.1):
    P_d = 100 (P_m - P_e) / P_e
where P_e is the curve power at the measured speed through water, moved to
the measured displacement: P_e = P_curve(V_m) (Delta_m / Delta_ref)^(2/3).

A negative speed loss and a positive power increase both mean the ship needs
more power than the reference curve for the same speed.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import schema as s
from .curves import ReferenceCurves


def performance_values(df: pd.DataFrame, curves: ReferenceCurves) -> pd.DataFrame:
    """Add the selected curve, expected speed and power, PV and PPV."""
    out = df.copy()
    disp = out[s.DISPLACEMENT].to_numpy(float)
    trim = out[s.TRIM].to_numpy(float)
    stw = out[s.STW].to_numpy(float)
    p_corr = out["corrected_power"].to_numpy(float)
    idx = curves.select(disp, trim)

    n = len(out)
    names = np.full(n, None, dtype=object)
    ref_disp = np.full(n, np.nan)
    ref_trim = np.full(n, np.nan)
    v_e = np.full(n, np.nan)
    p_e = np.full(n, np.nan)
    p_in = np.zeros(n, bool)
    v_in = np.zeros(n, bool)
    for k, curve in enumerate(curves):
        m = idx == k
        if not m.any():
            continue
        ratio = disp[m] / curve.displacement
        names[m] = curve.name
        ref_disp[m] = curve.displacement
        ref_trim[m] = curve.trim
        v_e[m] = curve.speed(p_corr[m]) * ratio ** (-2.0 / 9.0)
        p_e[m] = curve.power(stw[m]) * ratio ** (2.0 / 3.0)
        p_in[m] = (p_corr[m] >= curve.p_min) & (p_corr[m] <= curve.p_max)
        v_in[m] = (stw[m] >= curve.v_min) & (stw[m] <= curve.v_max)

    out["curve"] = names
    out["curve_displacement"] = ref_disp
    out["curve_trim"] = ref_trim
    out["power_in_curve_range"] = p_in
    out["speed_in_curve_range"] = v_in
    out["expected_speed"] = v_e
    out["expected_power"] = p_e
    with np.errstate(invalid="ignore", divide="ignore"):
        out["speed_loss"] = 100.0 * (stw - v_e) / v_e
        out["power_increase"] = 100.0 * (p_corr - p_e) / p_e
    return out
