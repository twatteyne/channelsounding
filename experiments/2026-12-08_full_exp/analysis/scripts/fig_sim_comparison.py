#!/usr/bin/env python3
"""Separate analysis (not in the paper): measurements of 2026-12-10 and -11 vs simulation of protocol v2.

(a) Error vs distance, 72 channels, cs_de IFFT: run medians after the far calibration (dots),
    their mean (line), and the simulated bias after 1 m calibration shifted by its mean over
    10-20.2 m (same calibration as the measurement), band = simulated between-placement sigma.
(b) Initiator RSSI, 72-channel runs, and the simulated level (cards on edge at 1.30 m).
(c) Within-run robust sigma of the IFFT, 72-channel runs, and the simulated procedure-to-procedure
    sigma (3 cm). A robust sigma of 0 is drawn at FLOOR.
(d) Energy saving per procedure vs 72 channels: measured (initiator, console included, median of
    the runs) and simulated (reflector, Schex et al.).
Simulation values: analysis/simulation_reference.csv. Open markers: repeats (2026-12-10 13:58-14:13).
Output: results/simulation/fig_sim_comparison.pdf/.png
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from common import DISTANCES_CM, EXP, RESULTS
from figstyle import REF_COLOR, STYLE, save

OUT = RESULTS / "simulation"
FAR = [10.0, 15.0, 19.8, 20.0, 20.2]
DIST = [d / 100 for d in DISTANCES_CM]       # 10 distances, 5.0 m from 2026-12-11
POS = {d: k for k, d in enumerate(DIST)}
FLOOR = 0.022
SIM_LABEL = "simulation"


def sim_by_distance(sim: pd.DataFrame, item: str) -> pd.Series:
    s = sim[sim.item == item].copy()
    s["d"] = s.condition.str.extract(r"d=([\d.]+)").astype(float)
    s = s[s.d.isin(DIST)]                  # distances both simulated and measured
    return s.set_index("d").value.sort_index()


def runs_scatter(ax, r: pd.DataFrame, col: str, color: str, marker: str) -> None:
    x = r.distance_m.map(POS)
    am = r.repeat_pm == 0
    ax.scatter(x[am], r[col][am], s=12, marker=marker, color=color, alpha=0.75, linewidths=0, zorder=3)
    ax.scatter(x[~am], r[col][~am], s=12, marker=marker, facecolors="none", edgecolors=color,
               linewidths=0.8, zorder=3)


def distance_axis(ax) -> None:
    ax.set_xticks(range(len(DIST)))
    ax.set_xticklabels([f"{d:g}" for d in DIST], rotation=45)
    ax.set_xlabel("True distance (m)")
    ax.grid(axis="x", visible=False)


def main() -> None:
    sim = pd.read_csv(EXP / "analysis" / "simulation_reference.csv")
    runs = pd.read_csv(RESULTS / "run_metrics.csv")
    r72 = runs[(runs.emulated == 0) & (runs.estimator == "ifft") & (runs.subset == "C72")]
    eruns = pd.read_csv(RESULTS / "energy_runs.csv")
    color, marker, _ = STYLE["C72"]

    fig, axs = plt.subplots(2, 2, figsize=(7.16, 4.6), gridspec_kw={"hspace": 0.75, "wspace": 0.3})
    a, b, c, d = axs.ravel()

    bias = sim_by_distance(sim, "bias_cal1m_ifft")
    bias = bias - bias.loc[FAR].mean()
    bsd = sim_by_distance(sim, "between_sd_ifft").reindex(bias.index)
    xs = [POS[v] for v in bias.index]
    a.fill_between(xs, bias - bsd, bias + bsd, color=REF_COLOR, alpha=0.15, lw=0, zorder=1)
    a.plot(xs, bias.values, color=REF_COLOR, ls="--", lw=1, label=SIM_LABEL, zorder=2)
    runs_scatter(a, r72, "median_e_cal_far", color, marker)
    m = r72.groupby("distance_m").median_e_cal_far.mean()
    a.plot([POS[v] for v in m.index], m.values, color=color, marker=marker, ms=4, lw=1.2,
           label="measured, 72 ch", zorder=4, markeredgecolor="white", markeredgewidth=0.5)
    a.axhline(0, color="#999999", lw=0.6, zorder=0)
    a.set_ylabel("Error after far calibration (m)")
    a.set_title("(a) error vs distance, cs_de IFFT", loc="left")
    a.legend(loc="lower left")
    distance_axis(a)

    rs = sim_by_distance(sim, "rssi")
    runs_scatter(b, r72, "rssi_init_dbm", color, marker)
    b.scatter([], [], s=12, marker=marker, color=color, label="measured, 72 ch")
    b.scatter(rs.index.map(POS), rs.values, marker="x", s=24, color=REF_COLOR, lw=1.2, label=SIM_LABEL, zorder=2)
    b.set_ylabel("Initiator RSSI (dBm)")
    b.set_ylim(-80, -20)
    b.set_title("(b) received level", loc="left")
    b.legend(loc="upper right")
    distance_axis(b)

    within = float(sim[sim.item == "within_sd"].value.iloc[0])
    r = r72.assign(sd_plot=r72.robust_sd_e.clip(lower=FLOOR))
    runs_scatter(c, r, "sd_plot", color, marker)
    c.scatter([], [], s=12, marker=marker, color=color, label="measured, 72 ch")
    c.axhline(within, color=REF_COLOR, ls="--", lw=1, label=f"{SIM_LABEL} ({within * 100:.0f} cm)")
    c.set_yscale("log")
    c.set_yticks([0.03, 0.1, 0.3, 1])
    c.set_yticklabels(["0.03", "0.1", "0.3", "1"])
    c.minorticks_off()
    c.set_ylim(0.02, 8)
    c.set_ylabel("Within-run robust σ (m)")
    c.set_title("(c) dispersion within a run", loc="left")
    c.legend(loc="upper right")
    distance_axis(c)

    gain = sim[sim.item == "energy_gain_vs_c72"].set_index("condition").value
    e = eruns.groupby("n_channels").e_proc_mj.median()
    for k, n in enumerate((54, 36)):
        col, mk, lab = STYLE[f"C{n}"]
        meas = (1 - e[n] / e[72]) * 100
        d.scatter(k - 0.12, meas, s=30, marker=mk, color=col, zorder=3)
        d.scatter(k + 0.12, gain[f"C{n}"] * 100, s=30, marker="x", color=REF_COLOR, lw=1.2, zorder=3)
        d.text(k - 0.2, meas, f"{meas:.0f} %", ha="right", va="center", fontsize=7)
        d.text(k + 0.2, gain[f"C{n}"] * 100, f"{gain[f'C{n}'] * 100:.0f} %", ha="left", va="center", fontsize=7)
    d.set_xticks([0, 1])
    d.set_xticklabels(["54 ch", "36 ch"])
    d.set_xlim(-0.7, 1.7)
    d.set_ylim(0, 70)
    d.set_ylabel("Energy saving vs 72 ch (%)")
    d.set_title("(d) energy per procedure", loc="left")
    d.grid(axis="x", visible=False)
    d.legend(handles=[
        Line2D([], [], ls="", marker="s", color=STYLE["C54"][0], label="measured, 54 ch (initiator)"),
        Line2D([], [], ls="", marker="^", color=STYLE["C36"][0], label="measured, 36 ch (initiator)"),
        Line2D([], [], ls="", marker="x", color=REF_COLOR, mew=1.2, label="simulation (reflector)"),
    ], loc="upper left")
    save(fig, "fig_sim_comparison", OUT)


if __name__ == "__main__":
    main()
