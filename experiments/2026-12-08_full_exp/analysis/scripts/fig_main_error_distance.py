#!/usr/bin/env python3
"""Main figure: ranging error vs distance for 72, 54 and 36 channels (firmware runs), cs_de IFFT,
after a constant offset estimated on the C72 runs at 10-20.2 m. One marker per run (its median
error), line = mean of the run medians; open markers = repeats (2026-12-10 13:58-14:13; 5.2 m on 2026-12-11 after the incident). Distances are
shown as categories (the triplets 0.8/1.0/1.2, 4.8/5.0/5.2, 19.8/20.0/20.2 m would overlap).
Measurements only: the comparison with the simulation is a separate analysis
(fig_sim_comparison.py). Output: results/figures/fig_main_error_distance.pdf/.png
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import DISTANCES_CM, RESULTS
from figstyle import COLUMN_IN, STYLE, save

DODGE = {"C72": -0.22, "C54": 0.0, "C36": 0.22}
DIST = [d / 100 for d in DISTANCES_CM]       # 14 distances, 4.9-5.2 m from 2026-12-11
POS = {d: k for k, d in enumerate(DIST)}



def main() -> None:
    runs = pd.read_csv(RESULTS / "run_metrics.csv")
    runs = runs[(runs.emulated == 0) & (runs.estimator == "ifft")]
    fig, ax = plt.subplots(figsize=(COLUMN_IN, 2.5))
    ax.axvspan(POS[4.9] - 0.45, POS[5.2] + 0.45, color="#f2f2f2", zorder=0, lw=0)
    for sub in ("C72", "C54", "C36"):
        color, marker, label = STYLE[sub]
        r = runs[runs.subset == sub]
        x = r.distance_m.map(POS) + DODGE[sub]
        am = r.repeat_pm == 0
        ax.scatter(x[am], r.median_e_cal_far[am], s=12, marker=marker, color=color, alpha=0.7,
                   linewidths=0, zorder=2)
        ax.scatter(x[~am], r.median_e_cal_far[~am], s=12, marker=marker, facecolors="none",
                   edgecolors=color, linewidths=0.8, zorder=2)
        # mean of the run medians; no mean at 5.2 m, where the runs of Dec 11 split into two
        # conditions (RSSI -67 dBm before the incident, -58 dBm after): the line breaks there
        m = r.groupby("distance_m").median_e_cal_far.mean().reindex(DIST)
        m.loc[5.2] = np.nan
        ax.plot([POS[d] + DODGE[sub] for d in m.index], m.values, color=color, marker=marker, ms=4, lw=1.2,
                label=label, zorder=3, markeredgecolor="white", markeredgewidth=0.5)
    ax.axhline(0, color="#999999", lw=0.6, zorder=0)
    ax.set_xticks(range(len(DIST)))
    ax.set_xticklabels([f"{d:g}" for d in DIST], rotation=45)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("True distance (m)")
    ax.set_ylabel("Error after offset calibration (m)")
    ax.set_ylim(-1.7, 1.0)
    ax.text(POS[10.0] - 0.45, -1.2, "shaded: session of Dec 11\n5.2 m, filled: RSSI -67 dBm\n5.2 m, open: repeats, -58 dBm",
            fontsize=6, color="#444444", va="center")
    ax.legend(loc="lower left", ncol=3, bbox_to_anchor=(0.0, 1.0), borderaxespad=0.2)
    save(fig, "fig_main_error_distance")

    tab = runs.groupby(["distance_m", "subset"]).median_e_cal_far.agg(["mean", "min", "max", "size"])
    tab.round(3).to_csv(RESULTS / "fig_main_error_distance.csv")


if __name__ == "__main__":
    main()
