#!/usr/bin/env python3
"""Step 5f: do the conclusions hold with the estimators of Wieme et al. (FFT, MUSIC, MVDR)?

Separate robustness check, not a result of the paper. Estimators (superres_estimators.py, verbatim
copy of xiao_analyse/xiao_cs.py, and cs_estimators.py):
  fft         4096-point IFFT of the channel response, highest peak (Wieme "FFT")
  music       MUSIC, 4 paths, first peak within 6 dB of the maximum
  music_owcr  MUSIC on the one-way channel response (OWCR), 3 paths, highest peak
  mvdr        MVDR (Capon), highest peak
Settings fixed before looking at the results: those of the Wieme reproduction (MUSIC_CFG,
MUSIC_OWCR_CFG, MVDR_CFG), with ONE change: the search range dmax goes from 12 m (8 m for OWCR)
to 25 m, otherwise 15 to 20.2 m cannot be estimated. Nothing is tuned on these data.

Same procedures and subsets as 07_procedures.py: every run in its firmware configuration, and
C54, C36, C36-sb emulated on the procedures of every C72 run. The cs_de IFFT and the LS slope of
results/procedures.csv are added to the tables for reference.

Note: MUSIC and MVDR need a uniform frequency grid. array_vector() fills the missing channels
of the grid by linear interpolation (gap 23-25 MHz in every subset; one channel in four in C54;
none in C36, whose grid step is 2 MHz).

Same metrics as 08_run_metrics.py / 11_robustness.py: offset per estimator from the firmware C72
runs at 10-20.2 m (far_in), run = statistical unit, robust sigma = 1.4826 MAD.
Outputs (analysis/results/): superres_procedures.csv (not versioned), superres_runs.csv,
superres_accuracy.csv, superres_paired.csv, superres.md
"""
from __future__ import annotations

import os
import sys
import time
from multiprocessing import Pool

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")     # one BLAS thread per worker: no oversubscription in Pool()

import numpy as np  # noqa: E402
import pandas as pd

from common import CHANNEL_MAPS, EXP, RESULTS, TRIMMED, load_meta, log_day, read_csv, read_log, \
    validate

sys.path.insert(0, str(EXP.parent / "2026-12-10_channels-energy-distance" / "analysis"))
import cs_estimators as xc  # noqa: E402
import superres_estimators as sr  # noqa: E402

DMAX = 25.0
MUSIC = {**sr.MUSIC_CFG, "dmax": DMAX}
OWCR = {**sr.MUSIC_OWCR_CFG, "dmax": DMAX}
MVDR = {**sr.MVDR_CFG, "dmax": DMAX}
NEW = ("fft", "music", "music_owcr", "mvdr")
REF = ("ifft", "slope")                       # from results/procedures.csv
LABEL = {"ifft": "cs_de IFFT", "slope": "LS slope", "fft": "FFT 4096", "music": "MUSIC",
         "music_owcr": "MUSIC + OWCR", "mvdr": "MVDR"}
SUBSETS = {"C72": CHANNEL_MAPS[72], "C54": CHANNEL_MAPS[54], "C36": CHANNEL_MAPS[36],
           "C36sb": CHANNEL_MAPS[72][:36]}
FAR = (10.0, 15.0, 19.8, 20.0, 20.2)


def robust_sd(x: pd.Series) -> float:
    x = x.dropna()
    return float(1.4826 * np.median(np.abs(x - x.median()))) if len(x) else np.nan


def to_md(df: pd.DataFrame, index: bool = True) -> str:
    df = df.reset_index() if index else df
    cols = [" / ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(out)


def estimate(steps: np.ndarray) -> dict:
    g, mask = xc.channel_response(steps)
    return {"fft": xc.est_fft(g, mask), "music": sr.est_music(g, mask, **MUSIC),
            "music_owcr": sr.est_music(g, mask, **OWCR), "mvdr": sr.est_mvdr(g, mask, **MVDR)}


def one_run(r: dict) -> list[dict]:
    stem, n = r["run"], int(r["n_channels"])
    log = read_log(TRIMMED / f"{stem}_init.txt", log_day(load_meta(stem)))
    validate(log, n)
    subsets = [(f"C{n}", 0)] + ([("C54", 1), ("C36", 1), ("C36sb", 1)] if n == 72 else [])
    rows = []
    for p in log.procedures:
        steps = np.array(p.iq, dtype=int)
        for name, emulated in subsets:
            sub = steps[np.isin(steps[:, 2], SUBSETS[name])]
            rows.append({"run": stem, "distance_m": float(r["distance_m"]), "n_channels_fw": n,
                         "subset": name, "emulated": emulated, "counter": p.counter,
                         **estimate(sub)})
    return rows


def compute() -> pd.DataFrame:
    runs = read_csv(TRIMMED / "manifest.csv")
    t = time.time()
    with Pool() as pool:
        rows = [x for rr in pool.imap(one_run, runs) for x in rr]
    d = pd.DataFrame(rows)
    d.round(4).to_csv(RESULTS / "superres_procedures.csv", index=False)
    print(f"{len(d)} estimates, {len(runs)} runs, {time.time() - t:.0f} s")
    return d


def main() -> None:
    d = compute() if "--reuse" not in sys.argv else pd.read_csv(RESULTS / "superres_procedures.csv")
    ref = pd.read_csv(RESULTS / "procedures.csv",
                      usecols=["run", "subset", "counter", "ifft_m", "slope_m"])
    ref = ref.rename(columns={"ifft_m": "ifft", "slope_m": "slope"})
    d = d.merge(ref, on=["run", "subset", "counter"], how="left", validate="one_to_one")
    assert d.ifft.notna().mean() > 0.99, "procedures.csv does not match: run 07_procedures.py first"
    ests = REF + NEW
    long = d.melt(id_vars=["run", "distance_m", "n_channels_fw", "subset", "emulated", "counter"],
                  value_vars=list(ests), var_name="estimator", value_name="estimate")
    long["e"] = long.estimate - long.distance_m
    at_edge = long.estimator.isin(("music", "music_owcr", "mvdr")) & (long.estimate >= DMAX - 0.1)

    # offset per estimator: firmware C72 runs at 10-20.2 m, mean of the run medians (far_in)
    fw = long[long.emulated == 0]
    med = fw.groupby(["run", "estimator", "subset", "distance_m"]).e.median().rename("m").reset_index()
    off = med[(med.subset == "C72") & med.distance_m.isin(FAR)].groupby("estimator").m.mean()
    long["e_cal"] = long.e - long.estimator.map(off)
    long["out1m"] = long.e_cal.abs() > 1.0

    g = long.groupby(["run", "distance_m", "subset", "emulated", "estimator"])
    runs = g.agg(n=("e", "size"), n_nan=("estimate", lambda s: s.isna().sum()),
                 median_e_cal=("e_cal", "median"), mae_cal=("e_cal", lambda s: s.abs().mean()),
                 p90_cal=("e_cal", lambda s: s.abs().quantile(0.9)),
                 robust_sd=("e", robust_sd), share_out1m=("out1m", "mean")).reset_index()
    runs = runs.merge(at_edge.groupby([long.run, long.subset, long.estimator]).mean()
                      .rename("share_at_dmax").reset_index(), on=["run", "subset", "estimator"])
    runs.round(4).to_csv(RESULTS / "superres_runs.csv", index=False)

    f = runs[runs.emulated == 0]
    acc = f.groupby(["estimator", "subset"]).agg(
        n_runs=("run", "size"), mae_median_run=("mae_cal", "median"),
        p90_median_run=("p90_cal", "median"), robust_sd_median=("robust_sd", "median"),
        abs_bias_mean_run=("median_e_cal", lambda s: s.abs().mean()),
        share_out1m=("share_out1m", "mean"), share_at_dmax=("share_at_dmax", "mean"),
        n_nan=("n_nan", "sum")).reset_index()
    acc["offset_m"] = acc.estimator.map(off)
    acc.round(4).to_csv(RESULTS / "superres_accuracy.csv", index=False)
    by_d = f[f.subset == "C72"].pivot_table(index="distance_m", columns="estimator",
                                            values="median_e_cal", aggfunc="mean")[list(ests)]

    # paired: same procedures of the firmware C72 runs, subset C vs C72 (as 08_run_metrics.py)
    emu = long[long.n_channels_fw == 72]
    r72 = emu[emu.subset == "C72"][["run", "counter", "estimator", "e"]]
    pair = emu[emu.subset != "C72"].merge(r72, on=["run", "counter", "estimator"],
                                          suffixes=("", "_72"))
    pair["de"] = pair.e - pair.e_72
    pr = pair.groupby(["run", "distance_m", "subset", "estimator"]).agg(
        median_de=("de", "median"), robust_sd=("e", robust_sd),
        robust_sd_72=("e_72", robust_sd)).reset_index()
    pr["sd_ratio"] = pr.robust_sd / pr.robust_sd_72
    pr.round(4).to_csv(RESULTS / "superres_paired.csv", index=False)
    ps = pr.replace([np.inf], np.nan).groupby(["estimator", "subset"]).agg(
        runs=("run", "size"), median_de=("median_de", "median"),
        max_abs_median_de=("median_de", lambda s: s.abs().max()),
        sd_ratio_median=("sd_ratio", "median"),
        sd_ratio_p10=("sd_ratio", lambda s: s.quantile(0.1)),
        sd_ratio_p90=("sd_ratio", lambda s: s.quantile(0.9))).reset_index()

    order = {e: k for k, e in enumerate(ests)}
    acc = acc.sort_values(["estimator", "subset"], key=lambda s: s.map(order) if s.name == "estimator" else s)
    ps = ps.sort_values(["estimator", "subset"], key=lambda s: s.map(order) if s.name == "estimator" else s)
    md = ["# Wieme et al. estimators on the same data (generated by 12_superres.py)", "",
          f"Settings: Wieme reproduction, dmax = {DMAX:g} m. Offset per estimator from the firmware "
          "C72 runs at 10-20.2 m. Firmware runs for accuracy; same procedures for the paired part.", "",
          "## Accuracy, firmware runs (median over runs; m)", "",
          to_md(acc.assign(estimator=acc.estimator.map(LABEL)).round(3), index=False), "",
          "## Mean of the C72 run medians after calibration, per distance (m)", "",
          to_md(by_d.rename(columns=LABEL).round(2)), "",
          "## Paired channel reduction (same procedures as C72)", "",
          to_md(ps.assign(estimator=ps.estimator.map(LABEL)).round(3), index=False), ""]
    (RESULTS / "superres.md").write_text("\n".join(md))
    print(acc[acc.subset.isin(["C72", "C54", "C36"])][["estimator", "subset", "n_runs", "mae_median_run",
          "p90_median_run", "robust_sd_median", "share_out1m", "share_at_dmax", "offset_m"]]
          .round(3).to_string(index=False))
    print(ps.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
