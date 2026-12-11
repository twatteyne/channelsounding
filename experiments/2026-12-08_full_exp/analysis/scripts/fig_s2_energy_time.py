#!/usr/bin/env python3
"""Secondary figure 2: time and energy of one procedure on the initiator (LPM01A, 1.8 V).

(a) Mean current over one 100 ms procedure period (median over the runs of each configuration,
    profiles aligned on the start of the CS burst), first 40 ms.
(b) Energy per procedure vs number of channels: one marker per run (whole period, console
    output included) and CS burst only, linear fits; grey: savings predicted by the simulation
    report (reflector, Schex et al.) applied to the measured 72-channel value.
Output: results/figures/fig_s2_energy_time.pdf/.png
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import EXP, RESULTS
from figstyle import COLUMN_IN, SIM_COLOR, STYLE, save


def main() -> None:
    prof = pd.read_csv(RESULTS / "energy_profile_mean.csv")
    runs = pd.read_csv(RESULTS / "energy_runs.csv")
    fit = pd.read_csv(RESULTS / "energy_fit.csv").set_index("quantity")
    sim = pd.read_csv(EXP / "analysis" / "simulation_reference.csv")
    gain = sim[sim.item == "energy_gain_vs_c72"].set_index("condition").value

    fig, (a, b) = plt.subplots(2, 1, figsize=(COLUMN_IN, 3.7),
                               gridspec_kw={"hspace": 0.55})
    for n in (72, 54, 36):
        color, marker, label = STYLE[f"C{n}"]
        g = prof[(prof.n_channels == n) & (prof.t_ms <= 40)]
        t_b = runs[runs.n_channels == n].t_burst_ms.median()
        a.plot(g.t_ms, g.i_ma_median, color=color, lw=1, label=f"{label}, burst {t_b:.1f} ms")
    a.set_xlim(0, 40)
    a.set_xlabel("Time in the procedure period (ms)")
    a.set_ylabel("Current (mA)")
    a.set_title("(a) mean current of one procedure (initiator)", loc="left")
    a.set_ylim(-0.3, 13.5)
    a.set_yticks([0, 2, 4, 6, 8])
    a.legend(loc="upper right", ncol=1, bbox_to_anchor=(1.0, 1.05), handlelength=1.2)

    nn = np.array([36, 54, 72])
    for col, lab, ls in (("e_proc_mj", "whole period", "-"), ("e_burst_mj", "CS burst only", "--")):
        f = fit.loc[col]
        b.plot(nn, f.intercept + f.slope_per_channel * nn, color="#191919", lw=1, ls=ls,
               label=f"{lab}: {f.intercept * 1e3:.0f} + {f.slope_per_channel * 1e3:.1f} N µJ")
        for n in nn:
            color, marker, _ = STYLE[f"C{n}"]
            v = runs[runs.n_channels == n][col]
            b.scatter(n + np.random.default_rng(n).uniform(-1.2, 1.2, len(v)), v, s=8,
                      marker=marker, color=color, alpha=0.6, linewidths=0, zorder=3)
    e72 = runs[runs.n_channels == 72].e_proc_mj.median()
    b.plot(nn, [e72 * (1 - gain["C36"]), e72 * (1 - gain["C54"]), e72], color=SIM_COLOR, ls=":",
           marker="x", ms=4, lw=1, label="simulation savings (scaled)")
    b.set_xticks(nn)
    b.set_xlabel("Number of channels N")
    b.set_ylabel("Energy per procedure (mJ)")
    b.set_ylim(0, 0.75)
    b.set_title("(b) energy per procedure, one marker per run", loc="left")
    b.legend(loc="center right", bbox_to_anchor=(1.0, 0.36), handlelength=1.8)
    save(fig, "fig_s2_energy_time")


if __name__ == "__main__":
    main()
