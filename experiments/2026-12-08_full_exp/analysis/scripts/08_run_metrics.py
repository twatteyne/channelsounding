#!/usr/bin/env python3
"""Step 5b: error metrics per run, per (distance, subset) cell, and paired channel reduction.

Error of a procedure: e = estimate - declared distance (ground-truth reference points are not
documented yet, see FORMULAIRE). Procedures of a run are correlated, so the statistical unit is
the run: cells aggregate run-level values (3 to 5 runs per cell).

Calibration (constant offset, per estimator, from firmware C72 runs only):
  cal_far  offset = mean of the run medians at 10-20.2 m (recommended by the simulation report,
           sec. 2.1: insensitive to antenna height); in-sample for 10-20.2 m, say so.
  cal_1m   offset = mean of the run medians at 1.0 m (protocol sec. 11.2, used by the simulation).

Outputs (analysis/results/): run_metrics.csv, cell_metrics.csv, paired_emulation.csv,
calibration.csv.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RESULTS, run_start

ESTIMATORS = ["ifft", "slope", "phase_slope"]
FAR = (10.0, 15.0, 19.8, 20.0, 20.2)


def robust_sd(x: pd.Series) -> float:
    x = x.dropna()
    return float(1.4826 * np.median(np.abs(x - x.median()))) if len(x) else np.nan


def load() -> pd.DataFrame:
    d = pd.read_csv(RESULTS / "procedures.csv")
    t0 = {r: run_start(r) for r in d["run"].unique()}       # from the meta file, not the run name
    d["start"] = d["run"].map(lambda r: t0[r].strftime("%H%M%S"))
    d["session"] = d["run"].map(lambda r: t0[r].strftime("%Y%m%d"))   # 20261210 or 20261211
    # repeats recorded later in the same session: 2026-12-10 13:58-14:13 (the 2026-12-11 rule matched
    # the 5.2 m runs of 17:53-17:56, now left out of the analysis: it selects nothing)
    d["repeat_pm"] = (((d["session"] == "20261210") & (d["start"] >= "135800"))
                      | ((d["session"] == "20261211") & (d["start"] >= "175000"))).astype(int)
    long = []
    for est in ESTIMATORS:
        x = d[["run", "session", "start", "repeat_pm", "distance_m", "n_channels_fw", "subset", "emulated",
               "counter", "rssi_init_dbm", "q_not_high"]].copy()
        x["estimator"] = est
        x["estimate_m"] = d[f"{est}_m"]
        long.append(x)
    d = pd.concat(long, ignore_index=True)
    # phase slope is undefined without adjacent channels (C36: cs_de returns 0)
    d = d[~((d.estimator == "phase_slope") & d.subset.isin(["C36"]))]
    d["e"] = d.estimate_m - d.distance_m
    return d


def calibration(runs: pd.DataFrame) -> pd.DataFrame:
    fw72 = runs[(runs.subset == "C72") & (runs.emulated == 0)]
    rows = []
    for est, g in fw72.groupby("estimator"):
        rows.append({"estimator": est,
                     "offset_far_m": g[g.distance_m.isin(FAR)].median_e.mean(),
                     "offset_1m_m": g[g.distance_m == 1.0].median_e.mean(),
                     "n_runs_far": int(g.distance_m.isin(FAR).sum()),
                     "n_runs_1m": int((g.distance_m == 1.0).sum())})
    return pd.DataFrame(rows)


def main() -> None:
    d = load()
    keys = ["run", "session", "start", "repeat_pm", "distance_m", "n_channels_fw", "subset", "emulated",
            "estimator"]
    runs = d.groupby(keys).agg(
        n=("e", "size"), n_estimates=("e", "count"), median_e=("e", "median"), mean_e=("e", "mean"),
        sd_e=("e", "std"), robust_sd_e=("e", robust_sd), mae=("e", lambda s: s.abs().mean()),
        p90_abs_e=("e", lambda s: s.abs().quantile(0.9)),
        rssi_init_dbm=("rssi_init_dbm", "median"), q_not_high=("q_not_high", "mean"),
    ).reset_index()
    cal = calibration(runs)
    runs = runs.merge(cal[["estimator", "offset_far_m", "offset_1m_m"]], on="estimator")
    d = d.merge(cal[["estimator", "offset_far_m"]], on="estimator")
    d["e_cal"] = d.e - d.offset_far_m
    extra = d.groupby(keys).agg(
        mae_cal=("e_cal", lambda s: s.abs().mean()),
        p90_abs_e_cal=("e_cal", lambda s: s.abs().quantile(0.9))).reset_index()
    runs = runs.merge(extra, on=keys)
    runs["median_e_cal_far"] = runs.median_e - runs.offset_far_m
    runs["median_e_cal_1m"] = runs.median_e - runs.offset_1m_m
    runs.round(4).to_csv(RESULTS / "run_metrics.csv", index=False)
    cal.round(4).to_csv(RESULTS / "calibration.csv", index=False)

    cells = runs.groupby(["distance_m", "subset", "emulated", "estimator"]).agg(
        n_runs=("run", "size"),
        median_e=("median_e", "mean"), median_e_between_sd=("median_e", "std"),
        median_e_min=("median_e", "min"), median_e_max=("median_e", "max"),
        median_e_cal_far=("median_e_cal_far", "mean"), median_e_cal_1m=("median_e_cal_1m", "mean"),
        within_robust_sd=("robust_sd_e", "mean"), within_sd=("sd_e", "mean"),
        mae_cal=("mae_cal", "mean"), mae_cal_min=("mae_cal", "min"), mae_cal_max=("mae_cal", "max"),
        p90_abs_e_cal=("p90_abs_e_cal", "mean"), rssi_init_dbm=("rssi_init_dbm", "mean"),
        q_not_high=("q_not_high", "mean"),
    ).reset_index()
    cells.round(4).to_csv(RESULTS / "cell_metrics.csv", index=False)

    # paired: same procedures of the firmware C72 runs, subset C vs C72
    emu = d[d.n_channels_fw == 72]
    ref = emu[emu.subset == "C72"][["run", "counter", "estimator", "e", "e_cal"]]
    pair = emu[emu.subset != "C72"].merge(ref, on=["run", "counter", "estimator"],
                                          suffixes=("", "_72"))
    pair["de"] = pair.e - pair.e_72
    pair["dabs_cal"] = pair.e_cal.abs() - pair.e_cal_72.abs()
    pr = pair.groupby(["run", "distance_m", "subset", "estimator"]).agg(
        median_de=("de", "median"), mean_dabs_cal=("dabs_cal", "mean"),
        robust_sd=("e", robust_sd), robust_sd_72=("e_72", robust_sd),
        n_pairs=("de", "count")).reset_index()
    pr["sd_ratio"] = pr.robust_sd / pr.robust_sd_72
    pr.round(4).to_csv(RESULTS / "paired_emulation.csv", index=False)

    print(cal.round(3).to_string(index=False))
    s = pr.groupby(["subset", "estimator"]).agg(
        runs=("run", "size"), median_de_m=("median_de", "median"),
        max_abs_median_de=("median_de", lambda x: x.abs().max()),
        mean_dabs_cal_m=("mean_dabs_cal", "mean"), sd_ratio_median=("sd_ratio", "median"))
    print(s.round(3).to_string())


if __name__ == "__main__":
    main()
