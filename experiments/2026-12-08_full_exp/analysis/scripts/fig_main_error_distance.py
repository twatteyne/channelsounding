#!/usr/bin/env python3
"""Main figure: ranging error vs distance for 72, 54 and 36 channels (firmware runs), cs_de IFFT,
after a constant offset estimated on the C72 runs at 10-20.2 m. One marker per run (its median
error), line = mean of the run medians; open markers = repeats of 13:58-14:13. Distances are
shown as categories (the triplets 0.8/1.0/1.2, 4.8/5.0/5.2, 19.8/20.0/20.2 m would overlap).
Grey line: simulation of protocol v2 (same calibration: bias after 1 m calibration, shifted by its
mean over 10-20.2 m). Output: results/figures/fig_main_error_distance.pdf/.png
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import EXP, RESULTS
from figstyle import COLUMN_IN, SIM_COLOR, STYLE, save

FAR = [10.0, 15.0, 19.8, 20.0, 20.2]
DODGE = {"C72": -0.22, "C54": 0.0, "C36": 0.22}
DIST = [0.8, 1.0, 1.2, 2.0, 4.8, 5.0, 5.2, 10.0, 15.0, 19.8, 20.0, 20.2]
POS = {d: k for k, d in enumerate(DIST)}


def simulation() -> pd.Series:
    s = pd.read_csv(EXP / "analysis" / "simulation_reference.csv")
    s = s[s.item == "bias_cal1m_ifft"].copy()
    s["d"] = s.condition.str.extract(r"d=([\d.]+)").astype(float)
    s = s.set_index("d").value
    return s - s.loc[FAR].mean()


def main() -> None:
    runs = pd.read_csv(RESULTS / "run_metrics.csv")
    runs = runs[(runs.emulated == 0) & (runs.estimator == "ifft")]
    fig, ax = plt.subplots(figsize=(COLUMN_IN, 2.5))
    sim = simulation()
    ax.axvspan(POS[5.0] - 0.45, POS[5.2] + 0.45, color="#f2f2f2", zorder=0, lw=0)
    ax.plot([POS[d] for d in sim.index], sim.values, color=SIM_COLOR, ls="--", lw=1, label="simulation (72 ch)", zorder=1)
    for sub in ("C72", "C54", "C36"):
        color, marker, label = STYLE[sub]
        r = runs[runs.subset == sub]
        x = r.distance_m.map(POS) + DODGE[sub]
        am = r.repeat_pm == 0
        ax.scatter(x[am], r.median_e_cal_far[am], s=12, marker=marker, color=color, alpha=0.7,
                   linewidths=0, zorder=2)
        ax.scatter(x[~am], r.median_e_cal_far[~am], s=12, marker=marker, facecolors="none",
                   edgecolors=color, linewidths=0.8, zorder=2)
        m = r.groupby("distance_m").median_e_cal_far.mean()
        ax.plot([POS[d] + DODGE[sub] for d in m.index], m.values, color=color, marker=marker, ms=4, lw=1.2,
                label=label, zorder=3, markeredgecolor="white", markeredgewidth=0.5)
    ax.axhline(0, color="#999999", lw=0.6, zorder=0)
    ax.set_xticks(range(len(DIST)))
    ax.set_xticklabels([f"{d:g}" for d in DIST], rotation=45)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("True distance (m)")
    ax.set_ylabel("Error after offset calibration (m)")
    ax.set_ylim(-2.1, 0.9)
    ax.text(POS[5.2] + 0.55, -1.75, "5.0-5.2 m: morning runs\nwith ~5 dB lower RSSI\n(open: repeats at 14:00)",
            fontsize=6, color="#444444", va="center")
    ax.legend(loc="lower left", ncol=2, bbox_to_anchor=(0.0, 1.0), borderaxespad=0.2)
    save(fig, "fig_main_error_distance")

    tab = runs.groupby(["distance_m", "subset"]).median_e_cal_far.agg(["mean", "min", "max", "size"])
    tab.round(3).to_csv(RESULTS / "fig_main_error_distance.csv")


if __name__ == "__main__":
    main()
