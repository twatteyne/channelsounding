#!/usr/bin/env python3
"""Step 5e: robustness of the accuracy numbers to the calibration and to the 4.9-5.2 m runs.

Answers the review of the paper draft (2026-12-11):
- accuracy with and without calibration, and with an offset estimated out of sample;
- accuracy over the 14 distances and without 4.9-5.2 m (session of 2026-12-11), plus that session
  alone, and the 5.2 m runs before (17:37-17:44) and after (17:53-17:56) the incident of 17:45;
- duration model T(N) = T0 + N * T_channel and the fitted vs measured energy values.

Firmware runs only (no emulated subset). Error of a procedure: e = estimate - declared distance -
offset. Per run: MAE = mean |e|, P90 = 90th percentile of |e|, bias = median e. Summary per
configuration: median over the runs (as in the paper), and mean over the runs.

Offsets (constant, per estimator, from the firmware C72 runs, run median errors averaged):
  raw        no offset
  far_in     runs at 10-20.2 m, all of them (in-sample at those distances: the paper's choice)
  far_lodo   runs at 10-20.2 m, leaving out the distance of the evaluated run (out of sample)
  one_m_loro runs at 1.0 m, leaving out the evaluated run itself (out of sample)
Outputs (analysis/results/): robustness_accuracy.csv, robustness_offsets.csv,
robustness_duration.csv, robustness.md
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RESULTS

FAR = (10.0, 15.0, 19.8, 20.0, 20.2)
ZONE = (4.9, 5.0, 5.1, 5.2)      # session of 2026-12-11
ESTIMATORS = {"ifft": "cs_de IFFT", "slope": "LS slope"}
CALS = ("raw", "far_in", "far_lodo", "one_m_loro")


def to_md(df: pd.DataFrame, index: bool = True) -> str:
    """Markdown table without the optional tabulate dependency."""
    df = df.reset_index() if index else df
    cols = [" / ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(out)


def offsets_for(run_meds: pd.DataFrame, est: str) -> pd.DataFrame:
    """Offset applied to each run, per calibration."""
    m = run_meds[run_meds.estimator == est]
    c72 = m[m.subset == "C72"]
    far = c72[c72.distance_m.isin(FAR)]
    one = c72[c72.distance_m == 1.0]
    rows = []
    for r in m.itertuples():
        rows.append({
            "run": r.run, "estimator": est, "raw": 0.0,
            "far_in": far.median_e.mean(),
            "far_lodo": far[far.distance_m != r.distance_m].median_e.mean(),
            "one_m_loro": one[one.run != r.run].median_e.mean(),
        })
    return pd.DataFrame(rows)


def main() -> None:
    p = pd.read_csv(RESULTS / "procedures.csv")
    p = p[p.emulated == 0]
    p["start"] = p.run.str[9:15]
    p["late"] = ((p.run.str[:8] == "20261211") & (p.start >= "175000")).astype(int)
    long = []
    for est in ESTIMATORS:
        x = p[["run", "late", "distance_m", "subset", "counter"]].copy()
        x["estimator"] = est
        x["e_raw"] = p[f"{est}_m"] - p.distance_m
        long.append(x)
    d = pd.concat(long, ignore_index=True).dropna(subset=["e_raw"])
    run_meds = d.groupby(["run", "estimator", "subset", "distance_m"]).e_raw.median() \
        .rename("median_e").reset_index()
    off = pd.concat([offsets_for(run_meds, est) for est in ESTIMATORS], ignore_index=True)
    off.round(4).to_csv(RESULTS / "robustness_offsets.csv", index=False)
    d = d.merge(off, on=["run", "estimator"])

    runs = []
    for cal in CALS:
        e = d.e_raw - d[cal]
        g = d.assign(e=e, ae=e.abs()).groupby(
            ["run", "late", "estimator", "subset", "distance_m"])
        r = g.agg(mae=("ae", "mean"), p90=("ae", lambda s: s.quantile(0.9)),
                  bias=("e", "median")).reset_index()
        r["calibration"] = cal
        runs.append(r)
    runs = pd.concat(runs, ignore_index=True)

    sets = {
        "14 distances": lambda r: r,
        "without 4.9-5.2 m": lambda r: r[~r.distance_m.isin(ZONE)],
        "4.9-5.2 m (2026-12-11)": lambda r: r[r.distance_m.isin(ZONE)],
        "5.2 m, 17:37-17:44": lambda r: r[(r.distance_m == 5.2) & (r.late == 0)],
        "5.2 m, 17:53-17:56": lambda r: r[(r.distance_m == 5.2) & (r.late == 1)],
        "10-20.2 m only": lambda r: r[r.distance_m.isin(FAR)],
    }
    rows = []
    for name, f in sets.items():
        s = f(runs)
        for (est, cal, sub), g in s.groupby(["estimator", "calibration", "subset"]):
            rows.append({"distances": name, "estimator": est, "calibration": cal, "subset": sub,
                         "n_runs": len(g), "mae_median_run": g.mae.median(),
                         "p90_median_run": g.p90.median(), "mae_mean_run": g.mae.mean(),
                         "abs_bias_mean_run": g.bias.abs().mean(),
                         "bias_min": g.bias.min(), "bias_max": g.bias.max()})
    acc = pd.DataFrame(rows)
    acc.round(4).to_csv(RESULTS / "robustness_accuracy.csv", index=False)

    # duration and energy: linear model vs measured medians
    er = pd.read_csv(RESULTS / "energy_runs.csv")
    dur = []
    for col, unit in (("t_burst_ms", "ms"), ("e_proc_mj", "mJ"), ("e_burst_mj", "mJ")):
        b, a = np.polyfit(er.n_channels, er[col], 1)
        for n, g in er.groupby("n_channels"):
            dur.append({"quantity": col, "unit": unit, "n_channels": n, "n_runs": len(g),
                        "median_measured": g[col].median(), "fit": a + b * n,
                        "intercept": a, "slope_per_channel": b})
    dur = pd.DataFrame(dur)
    dur.round(5).to_csv(RESULTS / "robustness_duration.csv", index=False)

    md = ["# Robustness of the accuracy numbers (generated by 11_robustness.py)", ""]
    md += ["## Offsets (m)", "", off.groupby("estimator")[list(CALS[1:])].agg(["min", "max"])
           .round(3).pipe(to_md), ""]
    for est, lab in ESTIMATORS.items():
        md += [f"## {lab}: median over runs of the run MAE / P90 (m)", ""]
        a = acc[acc.estimator == est]
        t = a.pivot_table(index=["distances", "calibration"], columns="subset",
                          values=["mae_median_run", "p90_median_run"]).round(3)
        md += [to_md(t), ""]
    md += ["## Duration and energy: linear fit vs measured median", "",
           to_md(dur.round(4), index=False), ""]
    (RESULTS / "robustness.md").write_text("\n".join(md))
    sel = acc[(acc.estimator == "ifft")].pivot_table(
        index=["distances", "calibration"], columns="subset", values="mae_median_run").round(3)
    print(sel.to_string())
    print(dur.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
