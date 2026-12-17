"""Write the synthetic sample data file data/example_tanker.csv.gz.

The data are made up. They follow vessels/example_tanker.yaml and carry a known
hull and propeller fouling trend, so that a run shows the method recovering it:

* the ship leaves dry dock on 29 Dec 2023 with a clean hull;
* fouling then lowers the speed at a given power, about 3.5 % after one year
  (speed loss PV of -3.5 %);
* a hull cleaning and propeller polish on 15 Mar 2025 removes 70 % of it,
  after which fouling builds up again;
* a second dry docking, 10 to 31 Dec 2025, cleans the hull and applies a
  better coating, which fouls to at most 4 % instead of 6 %, so the year
  after it is better than the year after the first docking.

On top of that the file holds what real data hold: voyages in ballast and
laden with port calls between them, wind, waves and currents, shallow water
near the ports, manoeuvring, sensor noise, spikes, logger outages and a few
days without water temperature. Some laden voyages are part-laden, so that no
reference curve fits them. The ballast curve is 1 % pessimistic, as real model
test curves often are, so the ship sails 1 % faster in ballast than that
curve says.

Every column of the template (templates/DATA_FORMAT.md) is filled.

    python examples/make_example_data.py                     # the file in the repository
    python examples/make_example_data.py --interval 60       # 1-min samples (larger file)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import lfilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from iso19030 import schema as s  # noqa: E402
from iso19030.config import Vessel  # noqa: E402
from iso19030.constants import KNOT  # noqa: E402
from iso19030.wind import apply_wind_correction, relative_wind_from_true  # noqa: E402

OUT_OF_DOCK = pd.Timestamp("2023-12-29", tz="UTC")
CLEANING = pd.Timestamp("2025-03-15", tz="UTC")
CLEANING_REMOVES = 0.70           # share of the fouling speed loss removed by the cleaning
DOCK_2_START = pd.Timestamp("2025-12-10", tz="UTC")   # second dry docking, first and last day in dock
DOCK_2_END = pd.Timestamp("2025-12-31", tz="UTC")
OUT_OF_DOCK_2 = DOCK_2_END + pd.Timedelta(days=1)
FOULING_MAX_PCT = 6.0             # speed loss approaches this for a hull left alone ...
FOULING_MAX_PCT_NEW_COATING = 4.0  # ... or this with the coating of the second docking ...
FOULING_DAYS = 400.0              # ... with this time constant
BALLAST_CURVE_OFFSET_PCT = 1.0    # the ship is this much faster in ballast than the ballast curve says
MCR_KW, MCR_RPM = 13_500.0, 105.0
DAY = pd.Timedelta(days=1)


def fouling_speed_loss(t: pd.DatetimeIndex) -> np.ndarray:
    """The injected speed loss of fouling, in % (negative is slower)."""
    days = np.asarray((t - OUT_OF_DOCK) / DAY, float)
    cleaning_day = (CLEANING - OUT_OF_DOCK) / DAY

    def grown(d):
        return -FOULING_MAX_PCT * (1.0 - np.exp(-np.clip(d, 0, None) / FOULING_DAYS))

    left = (1.0 - CLEANING_REMOVES) * grown(cleaning_day)
    # Regrowth starts from the cleaned state, as if the hull had that many days of fouling.
    equivalent = -FOULING_DAYS * np.log(1.0 + left / FOULING_MAX_PCT)
    first = np.where(days < cleaning_day, grown(days), grown(equivalent + days - cleaning_day))
    # The second docking leaves a clean hull with a coating that fouls less.
    since_dock_2 = np.asarray((t - OUT_OF_DOCK_2) / DAY, float)
    second = -FOULING_MAX_PCT_NEW_COATING * (1.0 - np.exp(-np.clip(since_dock_2, 0, None) / FOULING_DAYS))
    return np.where(since_dock_2 >= 0, second, first)


def hydrostatic_displacement(v: Vessel, mean_draught, trim) -> np.ndarray:
    """Displacement (t) of the made-up hull in seawater: block coefficient rising with draught."""
    cb = 0.78 + 0.05 * (np.asarray(mean_draught) - 6.0) / 9.0
    return 1.025 * v.lpp * v.breadth * np.asarray(mean_draught) * cb * (1 + 0.002 * np.asarray(trim))


def ar1(n: int, dt_s: float, tau_h: float, rng) -> np.ndarray:
    """A stationary autoregressive process with unit variance and time constant tau_h hours."""
    phi = np.exp(-dt_s / (tau_h * 3600.0))
    return lfilter([np.sqrt(1 - phi**2)], [1, -phi], rng.standard_normal(n))


# Times the ship is out of service: at anchor for the cleaning, then in dry dock.
STOPS = [(CLEANING - DAY, CLEANING + 2 * DAY), (DOCK_2_START, OUT_OF_DOCK_2)]


def schedule(start: pd.Timestamp, end: pd.Timestamp, rng) -> pd.DataFrame:
    """Port calls and sea passages, alternating laden and ballast; the ship stops for the cleaning and the dry dock."""
    legs, t, laden = [], start, False
    while t < end:
        port = pd.Timedelta(hours=float(rng.uniform(30, 72)))
        stay = t + port
        for a, b in STOPS:                                         # a stop that begins in port lengthens the call
            if t <= a < stay:
                stay = max(stay, b)
        legs.append(("port", t, stay, "laden" if laden else "ballast"))
        t = stay
        laden = not laden
        sea = pd.Timedelta(days=float(rng.uniform(12, 18) if laden else rng.uniform(9, 14)))
        stop = next(((a, b) for a, b in STOPS if t < a < t + sea), None)
        if stop is not None:                                       # cut the voyage short for the stop
            legs.append(("sea", t, stop[0], "laden" if laden else "ballast"))
            legs.append(("port", stop[0], stop[1], "laden" if laden else "ballast"))
            t = stop[1]
            continue
        legs.append(("sea", t, t + sea, "laden" if laden else "ballast"))
        t += sea
    out = pd.DataFrame(legs, columns=["kind", "start", "end", "condition"])
    out["end"] = out["end"].clip(upper=end)
    return out[out["start"] < end].reset_index(drop=True)


def make(vessel_file: Path, start: str, end: str, interval_s: float, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    v = Vessel.from_yaml(vessel_file)
    curves = {c.name: c for c in v.curves}
    t0, t1 = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    t = pd.date_range(t0, t1, freq=f"{interval_s:g}s", inclusive="left")
    n = len(t)
    legs = schedule(t0, t1, rng)
    leg = np.searchsorted(legs["start"].to_numpy(), t.to_numpy(), side="right") - 1
    at_sea = legs["kind"].to_numpy()[leg] == "sea"
    since = np.asarray((t - pd.DatetimeIndex(legs["start"]).take(leg)) / pd.Timedelta(hours=1), float)
    until = np.asarray((pd.DatetimeIndex(legs["end"]).take(leg) - t) / pd.Timedelta(hours=1), float)

    # Per voyage: loading condition, static draughts, displacement, speed set point and course.
    nl = len(legs)
    cond = legs["condition"].to_numpy()
    part = (cond == "laden") & (rng.random(nl) < 0.15)               # part-laden: no reference curve fits
    t_fwd = np.where(cond == "laden", np.where(part, 12.4, 14.5), 7.2) + rng.normal(0, 0.12, nl)
    trim = np.where(cond == "laden", rng.normal(0, 0.15, nl), 2.0 + rng.normal(0, 0.15, nl))
    t_aft = t_fwd + trim
    v_set = np.where(cond == "laden", rng.uniform(11.3, 13.5, nl), rng.uniform(12.0, 14.5, nl))
    course = np.where(cond == "laden", 90.0, 270.0) + rng.normal(0, 4, nl)
    disp_leg = hydrostatic_displacement(v, (t_fwd + t_aft) / 2, t_aft - t_fwd) * (1 + rng.normal(0, 0.004, nl))
    # In port the ship loads or discharges: the next voyage's draughts apply from the middle of the call.
    nxt = np.minimum(np.arange(nl) + 1, nl - 1)
    src = np.where(at_sea | (since < until), leg, nxt[leg])
    draught_fwd, draught_aft, disp, condition = t_fwd[src], t_aft[src], disp_leg[src], cond[src]
    curve_name = cond[leg]

    # Weather: wind at anemometer height, waves, swell, current and temperatures, slowly varying, with seasons.
    winter = np.cos(2 * np.pi * (t.day_of_year.to_numpy() - 15) / 365.25)   # +1 mid-January, -1 mid-July
    wind = np.exp(np.log(6.5 + 1.2 * winter) + 0.45 * ar1(n, interval_s, 12, rng))
    wind = np.clip(wind + rng.normal(0, 0.5, n), 0, None)
    wind_dir = (200 + 60 * ar1(n, interval_s, 30, rng) + np.cumsum(rng.normal(0, 0.4, n))) % 360
    swell = np.exp(np.log(1.1) + 0.45 * ar1(n, interval_s, 48, rng))
    lag = np.exp(-interval_s / 21600)
    wind_sea = 0.018 * lfilter([1 - lag], [1, -lag], wind) ** 2
    waves = np.sqrt(wind_sea**2 + swell**2)
    current = 0.35 * ar1(n, interval_s, 6, rng)                       # kn, along the course
    water_t = 22 - 3.5 * winter + 0.8 * ar1(n, interval_s, 72, rng)
    air_t = water_t - 0.8 + 1.5 * np.sin(2 * np.pi * (t.hour.to_numpy() - 9) / 24) + rng.normal(0, 0.4, n)
    pressure = 1013.5 + 7 * ar1(n, interval_s, 48, rng) - 0.3 * (wind - 7)  # hPa

    # Engine and manoeuvring: a power set point with slow drift, ramped after departure and before arrival.
    ramp = np.clip(np.minimum(since, until) / 3.0, 0.25, 1.0)
    p_set = np.array([curves[c].power(min(max(vs, 10.5), 15.5)) for c, vs in zip(cond, v_set)]) * 1.05
    power = p_set[leg] * ramp**2.5 * (1 + 0.02 * ar1(n, interval_s, 8, rng)) * (1 + rng.normal(0, 0.006, n))
    power = np.where(at_sea, power, 0.0)
    manoeuvring = ramp < 1
    heading = np.where(
        at_sea,
        course[leg] + rng.normal(0, 0.5, n) + 0.05 * wind * rng.normal(0, 1, n)
        + np.where(manoeuvring, 25 * ar1(n, interval_s, 0.5, rng), 0),
        course[leg] + 40 * ar1(n, interval_s, 6, rng)) % 360
    rudder = np.where(at_sea, rng.normal(0, 0.6 + 0.08 * wind) + np.where(manoeuvring, rng.normal(0, 8, n), 0), 0.0)
    near_port = np.minimum(since, until)
    depth = np.where(at_sea,
                     np.where(near_port < 12, 18 + 2 * near_port**2, 3500 + 800 * ar1(n, interval_s, 24, rng)),
                     rng.uniform(18, 24, n))

    # Speed through water: the curve speed at the wind-corrected power, moved to the actual displacement
    # (Formula 1), less fouling and the effect of waves, plus the ballast curve offset.
    fouling = fouling_speed_loss(t)
    rel = np.radians(wind_dir - heading)
    loss = (fouling - 0.25 * waves**2 * (0.6 + 0.4 * np.cos(rel))      # % ; head seas cost most
            + np.where(curve_name == "ballast", BALLAST_CURVE_OFFSET_PCT, 0.0))

    def stw_at(sog_guess):
        frame = pd.DataFrame({s.TRUE_WIND_SPEED: wind, s.TRUE_WIND_DIR: wind_dir, s.SOG: sog_guess,
                              s.HEADING: heading, s.DRAUGHT_MEAN: (draught_fwd + draught_aft) / 2, s.POWER: power,
                              s.AIR_TEMP: air_t, s.AIR_PRESSURE: pressure * 100})
        corrected = apply_wind_correction(frame, v.wind_geometry, v.wind_coefficients, v.eta_d0, v.eta_dm)
        p_corr = corrected["corrected_power"].to_numpy()
        speed = np.zeros(n)
        for name, c in curves.items():
            m = (curve_name == name) & at_sea
            b, log_a = np.polyfit(np.log(c.speed_points), np.log(c.power_points), 1)
            beyond = (np.clip(p_corr[m], 1, None) / np.exp(log_a)) ** (1 / b)   # power law outside the curve
            inside = c.speed(p_corr[m])
            speed[m] = np.where(np.isfinite(inside), inside, beyond) * (disp[m] / c.displacement) ** (-2 / 9)
        return speed * (1 + loss / 100)

    stw = stw_at(np.where(at_sea, v_set[leg], 0.0))
    stw = stw_at(np.where(at_sea, stw + current, 0.0))
    stw = np.where(at_sea, stw + rng.normal(0, 0.05, n), np.abs(rng.normal(0, 0.08, n)))
    sog = np.where(at_sea, stw + current + rng.normal(0, 0.05, n), np.abs(rng.normal(0, 0.05, n)))
    rpm = np.where(at_sea, MCR_RPM * (power / MCR_KW) ** (1 / 3) * (1 + 0.3 * fouling / 100)
                   + rng.normal(0, 0.25, n), 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        torque = np.where(rpm > 1, power * 60 / (2 * np.pi * rpm), np.nan)  # kNm
    v_wr, psi_wr = relative_wind_from_true(wind, wind_dir, sog * KNOT, heading)

    # Position by dead reckoning, folded into a box of open ocean (made up; for maps only).
    step_nm = sog * interval_s / 3600
    lat = 24.0 + 4.0 * np.sin(np.cumsum(step_nm * np.cos(np.radians(heading))) / 60 / 8.0)
    east = np.cumsum(step_nm * np.sin(np.radians(heading)) / (60 * np.cos(np.radians(lat))))
    lon = -40.0 + 20.0 * np.sin(east / 20.0)                          # and within a band of longitude

    df = pd.DataFrame({
        s.TIMESTAMP: t.strftime("%Y-%m-%dT%H:%M:%SZ"),
        s.STW: stw.round(2), s.SOG: sog.round(2), s.POWER: power.round(0), s.TORQUE: torque.round(1),
        s.RPM: rpm.round(1), s.HEADING: heading.round(1),
        s.DRAUGHT_FWD: draught_fwd.round(2), s.DRAUGHT_AFT: draught_aft.round(2), s.DISPLACEMENT: disp.round(-1),
        s.REL_WIND_SPEED: v_wr.round(1), s.REL_WIND_DIR: psi_wr.round(0),
        s.TRUE_WIND_SPEED: wind.round(1), s.TRUE_WIND_DIR: wind_dir.round(0),
        s.WATER_DEPTH: depth.round(0), s.WATER_TEMP: water_t.round(1), s.AIR_TEMP: air_t.round(1),
        s.AIR_PRESSURE: pressure.round(1), s.RUDDER: rudder.round(1),
        s.WAVE_HEIGHT: waves.round(1), s.SWELL_HEIGHT: swell.round(1),
        s.LOADING_CONDITION: condition, s.LAT: lat.round(4), s.LON: lon.round(4),
    })

    # What real data also hold: spikes, logger outages and a water temperature sensor fault.
    for col, decimals in ((s.STW, 2), (s.POWER, 0)):
        spikes = rng.random(n) < 0.0005
        df.loc[spikes, col] = (df.loc[spikes, col] * rng.uniform(0.4, 1.6, spikes.sum())).round(decimals)
    fault = int(rng.integers(0, n - 1))
    df.loc[fault: fault + int(5 * 86400 / interval_s), s.WATER_TEMP] = np.nan
    keep = np.ones(n, bool)
    for _ in range(6):
        a = int(rng.integers(0, n - 1))
        keep[a: a + int(rng.uniform(6, 48) * 3600 / interval_s)] = False
    return df[keep][s.TEMPLATE_COLUMNS].reset_index(drop=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--vessel", type=Path, default=ROOT / "vessels" / "example_tanker.yaml")
    p.add_argument("--out", type=Path, default=ROOT / "data" / "example_tanker.csv.gz")
    p.add_argument("--start", default="2024-01-01")
    p.add_argument("--end", default="2027-01-01")
    p.add_argument("--interval", type=float, default=300.0, help="seconds between samples (default 300)")
    p.add_argument("--seed", type=int, default=19030)
    a = p.parse_args()
    df = make(a.vessel, a.start, a.end, a.interval, a.seed)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False, float_format="%.10g")
    print(f"wrote {a.out}: {len(df):,} rows, {a.out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
