#!/usr/bin/env python3
"""Secondary figure 3: received level and within-run dispersion vs distance, with the simulation.

(a) Initiator RSSI (median of each run, firmware runs, all configurations) and the level
    simulated for cards on edge at 1.30 m (grey crosses).
(b) Within-run dispersion of the cs_de IFFT (robust sigma of each run), with the simulated
    procedure-to-procedure sigma (3 cm, grey dashed); dotted: half of an IFFT bin (0.146 m).
Open markers: repeats of 13:58-14:13. A robust sigma of 0 (the IFFT stays on one bin for more
than half of the procedures) is drawn at the bottom of the axis (FLOOR). Output: results/figures/fig_s3_rssi_dispersion.pdf/.png
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import EXP, RESULTS
from figstyle import COLUMN_IN, SIM_COLOR, STYLE, save

DIST = [0.8, 1.0, 1.2, 2.0, 4.8, 5.0, 5.2, 10.0, 15.0, 19.8, 20.0, 20.2]
POS = {d: k for k, d in enumerate(DIST)}
DODGE = {"C72": -0.22, "C54": 0.0, "C36": 0.22}
BIN_M = 299_792_458.0 / (2 * 512 * 1e6)
FLOOR = 0.022          # robust sigma 0 (IFFT on one bin for most procedures) drawn at the floor


def main() -> None:
    runs = pd.read_csv(RESULTS / "run_metrics.csv")
    runs = runs[(runs.emulated == 0) & (runs.estimator == "ifft")]
    sim = pd.read_csv(EXP / "analysis" / "simulation_reference.csv")
    rs = sim[sim.item == "rssi"].copy()
    rs["d"] = rs.condition.str.extract(r"d=([\d.]+)").astype(float)

    fig, (a, b) = plt.subplots(2, 1, figsize=(COLUMN_IN, 3.9), sharex=True,
                               gridspec_kw={"hspace": 0.3})
    for ax in (a, b):
        ax.axvspan(POS[5.0] - 0.45, POS[5.2] + 0.45, color="#f2f2f2", zorder=0, lw=0)
    for sub in ("C72", "C54", "C36"):
        color, marker, label = STYLE[sub]
        r = runs[runs.subset == sub]
        x = r.distance_m.map(POS) + DODGE[sub]
        am = r.repeat_pm == 0
        r = r.assign(sd_plot=r.robust_sd_e.clip(lower=FLOOR))
        for ax, col in ((a, "rssi_init_dbm"), (b, "sd_plot")):
            ax.scatter(x[am], r[col][am], s=12, marker=marker, color=color, alpha=0.75,
                       linewidths=0, label=label if ax is a else None, zorder=3)
            ax.scatter(x[~am], r[col][~am], s=12, marker=marker, facecolors="none",
                       edgecolors=color, linewidths=0.8, zorder=3)
    a.scatter(rs.d.map(POS), rs.value, marker="x", s=22, color=SIM_COLOR, lw=1.2,
              label="simulation", zorder=2)
    a.set_ylabel("Initiator RSSI (dBm)")
    a.set_ylim(-80, -20)
    a.set_title("(a) received level", loc="left")
    a.legend(loc="upper right", ncol=2, handletextpad=0.2, columnspacing=0.8)

    b.axhline(0.03, color=SIM_COLOR, ls="--", lw=1, label="simulation (3 cm)")
    b.axhline(BIN_M / 2, color=SIM_COLOR, ls=":", lw=1, label="half IFFT bin")
    b.set_yscale("log")
    b.set_yticks([0.03, 0.1, 0.3, 1])
    b.set_yticklabels(["0.03", "0.1", "0.3", "1"])
    b.minorticks_off()
    b.set_ylim(0.02, 2.5)
    b.set_ylabel("Within-run robust σ (m)")
    b.set_title("(b) dispersion of cs_de IFFT within a run", loc="left")
    b.legend(loc="upper left")
    b.set_xticks(range(len(DIST)))
    b.set_xticklabels([f"{d:g}" for d in DIST], rotation=45)
    b.set_xlabel("True distance (m)")
    for ax in (a, b):
        ax.grid(axis="x", visible=False)
    save(fig, "fig_s3_rssi_dispersion")


if __name__ == "__main__":
    main()
