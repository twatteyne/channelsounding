#!/usr/bin/env python3
"""Secondary figure 2: time and energy of one procedure on the initiator (LPM01A, 1.8 V).

(a) Mean current over one 100 ms procedure period (median over the runs of each configuration,
    profiles aligned on the start of the CS burst), with the phases found by 09_energy_profile.py.
(b) Initiator energy per procedure split into phases (median over the runs, runs with a console
    backlog left out): the initiator's share of the exchange with the reflector (CS burst, RAS
    transfer, connection events, each above the idle floor), console output, idle floor and rest.
    The reflector was not measured. Right: exchange energy and its share.
Measurements only (the simulation is compared in fig_sim_comparison.py).
Output: results/figures/fig_s2_energy_time.pdf/.png
"""
from __future__ import annotations

import pandas as pd
import matplotlib.pyplot as plt

from common import RESULTS
from figstyle import COLUMN_IN, STYLE, TEXT, save

PHASES = [  # column(s), label, colour, text colour inside the segment
    (["e_cs"], "CS burst", "#f2a600", "#0b0b0b"),
    (["e_ras"], "RAS transfer", "#ee7fac", "#0b0b0b"),
    (["e_conn"], "conn. events", "#008a17", "#ffffff"),
    (["e_console"], "console", "#7a7a7a", "#ffffff"),
    (["e_idle", "e_other"], "idle + rest", "#c4c4c4", "#0b0b0b"),
]


def main() -> None:
    prof = pd.read_csv(RESULTS / "energy_profile_mean.csv")
    runs = pd.read_csv(RESULTS / "energy_runs.csv")
    summ = pd.read_csv(RESULTS / "energy_phases_summary.csv").set_index("n_channels")

    fig, (a, b) = plt.subplots(2, 1, figsize=(COLUMN_IN, 3.9),
                               gridspec_kw={"hspace": 0.6, "height_ratios": [1.15, 1]})
    for n in (72, 54, 36):
        color, marker, label = STYLE[f"C{n}"]
        g = prof[prof.n_channels == n]
        t_b = runs[runs.n_channels == n].t_burst_ms.median()
        a.plot(g.t_ms, g.i_ma_median, color=color, lw=0.9, label=f"{label}, burst {t_b:.1f} ms")
    for x, txt in ((5.5, "CS\nburst"), (21.5, "RAS"), (45, "console (UART)")):
        a.text(x, 9.3, txt, fontsize=6.5, color=TEXT, va="bottom")
    a.set_xlim(0, 100)
    a.set_xlabel("Time in the procedure period (ms)")
    a.set_ylabel("Current (mA)")
    a.set_title("(a) mean current of one procedure (initiator)", loc="left")
    a.set_ylim(-0.3, 15.5)
    a.set_yticks([0, 2, 4, 6, 8])
    a.legend(loc="upper right", ncol=3, bbox_to_anchor=(1.0, 1.04), handlelength=1.0,
             columnspacing=0.6, fontsize=6)

    ys = {72: 2, 54: 1, 36: 0}
    for n, y in ys.items():
        left = 0.0
        for cols, lab, col, ink in PHASES:
            v = float(summ.loc[n, cols].sum())
            b.barh(y, v, left=left, height=0.6, color=col, edgecolor="white", linewidth=1,
                   label=lab if n == 72 else None)
            if v > 0.04:
                b.text(left + v / 2, y, f"{v * 1e3:.0f}", ha="center", va="center", fontsize=6, color=ink)
            left += v
        ex = float(summ.loc[n, "e_exchange"])
        b.text(left + 0.012, y, f"{left * 1e3:.0f} µJ\nexch. {ex * 1e3:.0f} ({ex / left * 100:.0f} %)",
               va="center", fontsize=6, color=TEXT)
    b.set_yticks(list(ys.values()))
    b.set_yticklabels([f"{n} ch" for n in ys])
    b.set_xlim(0, 0.8)
    b.set_ylim(-0.5, 3.4)
    b.set_xlabel("Initiator energy per procedure (mJ); segments in µJ")
    b.set_title("(b) initiator energy per procedure by phase", loc="left")
    b.grid(axis="y", visible=False)
    b.legend(loc="upper left", ncol=5, bbox_to_anchor=(-0.02, 1.0), handlelength=0.9,
             columnspacing=0.5, handletextpad=0.3, fontsize=5.5)
    save(fig, "fig_s2_energy_time")


if __name__ == "__main__":
    main()
