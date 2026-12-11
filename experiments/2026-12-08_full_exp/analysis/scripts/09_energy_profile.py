#!/usr/bin/env python3
"""Step 5c: mean current profile of one procedure, radio-burst duration and energy vs channels.

The trimmed LPM window of a run covers exactly the periods of its N procedures (100 ms each). The
current is folded over the procedure period (best period searched within +/-0.2 ms of 100 ms)
to get the mean profile of one procedure (0.1 ms bins). The profile is aligned on the start of
the radio burst (first rise above THRESH_MA after >= 2 ms below it).

Per run: radio-burst duration (extent of the cluster of samples above THRESH_MA, segments less
than 1 ms apart merged; same with 5 mA for sensitivity), energy of the burst, energy of the whole period (= energy per procedure, trimmed/manifest.csv).
Linear fits over the runs: E_proc = a + b * N_channels and T_burst = a + b * N_channels.
Outputs (analysis/results/): energy_runs.csv, energy_profile_mean.csv, energy_fit.csv.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RESULTS, TRIMMED, load_meta

THRESH_MA = 4.0
MERGE_BINS = 10                 # 1 ms
BINS = 1000                      # 0.1 ms bins over 100 ms


def fold(i_a: np.ndarray, fs: float) -> tuple[float, np.ndarray]:
    t = np.arange(len(i_a)) / fs
    best = (-1.0, 0.1, None)
    for p in np.arange(0.0998, 0.10021, 0.00001):
        b = ((t % p) / p * BINS).astype(int)
        prof = np.bincount(b, i_a, BINS) / np.maximum(np.bincount(b, minlength=BINS), 1)
        if prof.std() > best[0]:
            best = (prof.std(), p, prof)
    return best[1], best[2]


def burst_cluster(prof_ma: np.ndarray, thresh: float = THRESH_MA, gap: int = MERGE_BINS):
    """(start bin, length in bins) of the CS burst: segments above `thresh` merged when separated
    by less than `gap` bins, longest cluster kept (connection events every 20 ms are ~0.5 ms
    spikes and stay separate)."""
    above = prof_ma > thresh
    k0 = int(np.argmin(above)) if not above.all() else 0       # start from a bin below thresh
    a = np.roll(above, -k0)
    segs, st = [], None
    for k, v in enumerate(np.r_[a, False]):
        if v and st is None:
            st = k
        elif not v and st is not None:
            segs.append([st, k])
            st = None
    clusters = []
    for sg in segs:
        if clusters and sg[0] - clusters[-1][1] < gap:
            clusters[-1][1] = sg[1]
        else:
            clusters.append(sg)
    start, end = max(clusters, key=lambda c: c[1] - c[0])
    return (start + k0) % BINS, end - start


def align(prof_ma: np.ndarray) -> np.ndarray:
    start, _ = burst_cluster(prof_ma)
    return np.roll(prof_ma, -start + 50)                # burst starts at 5 ms


def main() -> None:
    man = pd.read_csv(TRIMMED / "manifest.csv")
    rows, profiles = [], []
    for _, r in man.iterrows():
        meta = load_meta(r.run)
        fs, volt = meta["lpm"]["freq_hz"], meta["lpm"]["volt_mv"] / 1000
        i_a = np.loadtxt(TRIMMED / f"{r.run}_lpm.csv", delimiter=",", skiprows=1)[:, 1]
        period, prof = fold(i_a, fs)
        prof_ma = align(prof * 1e3)
        dt_ms = period * 1e3 / BINS
        _, n_burst = burst_cluster(prof_ma)
        burst = np.zeros(BINS, bool)
        burst[50:50 + n_burst] = True                   # aligned: burst cluster from bin 50
        _, n5 = burst_cluster(prof_ma, 5.0)
        rows.append({
            "run": r.run, "distance_m": r.distance_m, "n_channels": r.n_channels,
            "period_ms": round(period * 1e3, 3),
            "t_burst_ms": n_burst * dt_ms, "t_burst_5ma_ms": n5 * dt_ms,
            "e_burst_mj": volt * prof_ma[burst].sum() * dt_ms * 1e-3,
            "e_proc_mj": r.energy_per_procedure_mj,
            "e_profile_mj": volt * prof_ma.sum() * dt_ms * 1e-3,
            "mean_current_ma": r.mean_current_ma,
        })
        profiles.append(pd.DataFrame({"n_channels": r.n_channels, "run": r.run,
                                      "t_ms": np.arange(BINS) * dt_ms, "i_ma": prof_ma}))
    runs = pd.DataFrame(rows)
    runs.round(5).to_csv(RESULTS / "energy_runs.csv", index=False)
    prof = pd.concat(profiles)
    prof["t_ms"] = prof.t_ms.round(1)
    mean = prof.groupby(["n_channels", "t_ms"]).i_ma.agg(["median", lambda s: s.quantile(0.1),
                                                          lambda s: s.quantile(0.9)])
    mean.columns = ["i_ma_median", "i_ma_p10", "i_ma_p90"]
    mean.reset_index().round(4).to_csv(RESULTS / "energy_profile_mean.csv", index=False)

    fits = []
    for col in ("e_proc_mj", "e_burst_mj", "t_burst_ms", "t_burst_5ma_ms"):
        b, a = np.polyfit(runs.n_channels, runs[col], 1)
        res = runs[col] - (a + b * runs.n_channels)
        fits.append({"quantity": col, "intercept": a, "slope_per_channel": b,
                     "residual_sd": res.std(), "value_36": a + 36 * b, "value_54": a + 54 * b,
                     "value_72": a + 72 * b, "intercept_share_of_72": a / (a + 72 * b)})
    fits = pd.DataFrame(fits)
    fits.round(5).to_csv(RESULTS / "energy_fit.csv", index=False)
    print(runs.groupby("n_channels")[["period_ms", "t_burst_ms", "t_burst_5ma_ms", "e_burst_mj",
                                      "e_proc_mj", "e_profile_mj"]].median().round(3).to_string())
    print(fits.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
