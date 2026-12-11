#!/usr/bin/env python3
"""Secondary figure 1: channel reduction on the same procedures (paired, 40 C72 runs).

(a) CDF of the per-procedure difference e(C) - e(C72), cs_de IFFT: C54 and C36 keep the band,
    C36-sb keeps the 36 lowest channels (38 MHz).
(b) Within-run dispersion ratio sigma(C) / sigma(C72) (robust sigma, one marker per run) for the
    IFFT and the least-squares slope, with the noise-limited prediction sqrt(72/N). A ratio of 0
    means the IFFT of the subset stays on one bin for the whole run (robust sigma = 0).
Output: results/figures/fig_s1_channel_reduction.pdf/.png
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import RESULTS
from figstyle import COLUMN_IN, REF_COLOR, STYLE, save

SUBS = ["C54", "C36", "C36sb"]
N = {"C54": 54, "C36": 36, "C36sb": 36}


def main() -> None:
    p = pd.read_csv(RESULTS / "procedures.csv")
    p = p[p.n_channels_fw == 72]
    ref = p[p.subset == "C72"].set_index(["run", "counter"]).ifft_m
    pair = pd.read_csv(RESULTS / "paired_emulation.csv")

    fig, (a, b) = plt.subplots(2, 1, figsize=(COLUMN_IN, 3.7),
                               gridspec_kw={"height_ratios": [1, 1], "hspace": 0.55})
    for sub in SUBS:
        color, marker, label = STYLE[sub]
        x = p[p.subset == sub].set_index(["run", "counter"]).ifft_m
        de = (x - ref.reindex(x.index)).dropna().sort_values()
        y = np.arange(1, len(de) + 1) / len(de)
        a.plot(de.values, y, color=color, label=label, lw=1.4)
        k = np.searchsorted(y, 0.5)
        a.plot(de.values[k], 0.5, marker=marker, color=color, ms=5, markeredgecolor="white",
               markeredgewidth=0.5)
    a.axvline(0, color="#999999", lw=0.6)
    a.set_xlim(-2.0, 0.7)
    a.set_xlabel("Error difference with 72 ch, same procedure (m)")
    a.set_ylabel("CDF")
    a.set_title("(a) cs_de IFFT, 40 runs x 150 procedures", loc="left")
    a.legend(loc="upper left")

    xs = {("ifft", "C54"): 0, ("ifft", "C36"): 1, ("ifft", "C36sb"): 2,
          ("slope", "C54"): 4, ("slope", "C36"): 5, ("slope", "C36sb"): 6}
    rng = np.random.default_rng(0)
    for (est, sub), x0 in xs.items():
        color, marker, _ = STYLE[sub]
        r = pair[(pair.estimator == est) & (pair.subset == sub)].sd_ratio.dropna()
        b.scatter(x0 + rng.uniform(-0.18, 0.18, len(r)), r, s=7, marker=marker, color=color,
                  alpha=0.6, linewidths=0)
        b.plot([x0 - 0.3, x0 + 0.3], [r.median()] * 2, color="#191919", lw=1.2)
        b.plot([x0 - 0.3, x0 + 0.3], [np.sqrt(72 / N[sub])] * 2, color=REF_COLOR, lw=1, ls=":")
    b.axhline(1, color="#999999", lw=0.6)
    b.set_yticks([0, 1, 1.41, 2, 3, 4])
    b.set_yticklabels(["0", "1", "1.41", "2", "3", "4"])
    b.set_xticks(list(xs.values()))
    b.set_xticklabels(["54", "36", "36 sb"] * 2)
    b.grid(axis="x", visible=False)
    b.text(1, 3.75, "cs_de IFFT", ha="center", fontsize=7)
    b.text(5, 3.75, "LS slope", ha="center", fontsize=7)
    b.set_ylim(-0.1, 4.1)
    b.set_ylabel(r"$\sigma$(C) / $\sigma$(72 ch)")
    b.set_title(r"(b) within-run dispersion; bar: median, dotted: $\sqrt{72/N}$", loc="left")
    save(fig, "fig_s1_channel_reduction")


if __name__ == "__main__":
    main()
