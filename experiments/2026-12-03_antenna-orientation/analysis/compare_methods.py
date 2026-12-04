#!/usr/bin/env python3
"""Distance estimated by each method versus true distance, one panel per position.

Methods: RSSI (free space, calibrated at 1 m, fitted leave-one-out) and CS (ifft,
phase_slope, raw values from the board). Repeated files (same distance and position)
are averaged. Also writes the values as CSV next to the figure.

Usage: python compare_methods.py [raw_dir] [-o out.png]
(default: ../data/raw -> results/)
"""
import argparse
import csv
import math
import statistics as st
from pathlib import Path

import matplotlib.pyplot as plt

from plot_distance_estimate import read_estimates
from plot_rssi_distance import parse_name, read_pwr
from rssi_to_distance import A_FS, dist, fit

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
# key, label, color (validated categorical order), marker, linestyle
METHODS = [
    ("cal1m", "RSSI calibré 1 m", "#257de0", "o", "-"),
    ("fit", "RSSI ajusté (LOO)", "#f47230", "s", "-"),
    ("ifft", "CS ifft", "#00b894", "^", "--"),
    ("phase_slope", "CS phase_slope", "#f2a600", "D", "--"),
    ("fs", "RSSI espace libre", "#ee7fac", "v", ":"),
]


def load(log_dir):
    pts = []
    for p in sorted(Path(log_dir).glob("*.txt")):
        meta = parse_name(p.name)
        if not meta:
            continue
        rows = read_pwr(p)
        if len(rows) < 2:
            continue
        est = read_estimates(p)
        pts.append({"d": meta[0] / 100, "pos": meta[1],
                    "rssi": st.median([(r[2] + r[3]) / 2 for r in rows]),
                    "ifft": st.median(est["ifft"]), "phase_slope": st.median(est["phase_slope"])})
    a_1m = st.mean(p["rssi"] for p in pts if abs(p["d"] - 1.0) < 1e-6)
    for p in pts:
        a, n = fit([q for q in pts if q is not p])
        p["fs"] = dist(p["rssi"], A_FS, 2.0)
        p["cal1m"] = dist(p["rssi"], a_1m, 2.0)
        p["fit"] = dist(p["rssi"], a, n)
    # average repeated files
    table = {}
    for key in sorted({(p["d"], p["pos"]) for p in pts}):
        same = [p for p in pts if (p["d"], p["pos"]) == key]
        table[key] = {k: st.mean(p[k] for p in same) for k in ["rssi"] + [m[0] for m in METHODS]}
        table[key]["n_files"] = len(same)
    return table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log_dir", nargs="?", default=Path(__file__).resolve().parent.parent / "data" / "raw")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()
    out = (Path(args.out) if args.out
           else Path(__file__).resolve().parent / "results" / "compare_methods_by_position.png")
    table = load(args.log_dir)

    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.with_suffix(".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["true_m", "pos", "n_files", "rssi_dbm"] + [m[0] for m in METHODS])
        for (d, pos), v in sorted(table.items()):
            w.writerow([d, pos, v["n_files"], round(v["rssi"], 2)]
                       + [round(v[m[0]], 3) for m in METHODS])
    print(f"{'true':>4} {'pos':>3} {'rssi':>6} " + " ".join(f"{m[0]:>11}" for m in METHODS))
    for (d, pos), v in sorted(table.items()):
        print(f"{d:4.2f} {pos:3d} {v['rssi']:6.2f} "
              + " ".join(f"{v[m[0]]:11.2f}" for m in METHODS))

    plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2})
    positions = sorted({pos for _, pos in table})
    dists = sorted({d for d, _ in table})
    names = {1: "pos1 — parallèle", 2: "pos2 — face à face", 3: "pos3 — parallèle, autre sens"}
    fig, axes = plt.subplots(1, len(positions), figsize=(14, 5.2), sharey=True)
    lo, hi = min(dists) - 0.04, max(dists) + 0.04
    for ax, pos in zip(axes, positions):
        ax.plot([lo, hi], [lo, hi], color="#9c9c9c", lw=1.5, ls="--", zorder=1)
        ax.annotate("y = x", xy=(hi, hi), xytext=(-4, -12), textcoords="offset points",
                    ha="right", color=TEXT2, fontsize=8.5)
        for k, label, color, marker, ls in METHODS:
            ys = [table[(d, pos)][k] for d in dists]
            ax.plot(dists, ys, ls=ls, lw=2, color=color, marker=marker, ms=7, mec="white",
                    mew=1.5, label=label, zorder=3)
        ax.set_title(names.get(pos, f"pos{pos}"), fontsize=10, color=TEXT, loc="left")
        ax.set_xlabel("distance réelle (m)")
        ax.set_xticks(dists)
        ax.set_xlim(lo, hi)
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
    axes[0].set_ylabel("distance estimée (m)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=len(METHODS), frameon=False,
               fontsize=9.5, bbox_to_anchor=(0.5, 0.0))
    fig.suptitle("Distance estimée par méthode, par position (RSSI : modèle log-distance ; "
                 "CS : valeurs brutes du sample)", fontsize=11, color=TEXT, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out, dpi=150)
    print(f"\n-> {out}\n-> {out.with_suffix('.csv')}")


if __name__ == "__main__":
    main()
