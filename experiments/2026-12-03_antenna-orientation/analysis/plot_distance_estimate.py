#!/usr/bin/env python3
"""Estimated distance (ifft, phase_slope) versus true distance, one curve per position.

Reads the lines printed by ras_initiator:
  "Latest distance estimates on antenna path 0: ifft: X, phase_slope: Y meters"
(each value is already the median of the last 9 procedures, computed on the board).
For each file: median and standard deviation of these values.
Prints per-position bias and a linear fit  d_est = a * d_true + b.

Usage: python plot_distance_estimate.py [raw_dir] [-o out.png]
(default: ../data/raw -> results/)
"""
import argparse
import math
import re
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

from plot_rssi_distance import COLORS, DODGE_CM, MARKERS, parse_name

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
RE_EST = re.compile(r"ifft: ([-\d.na]+), phase_slope: ([-\d.na]+)")
ESTIMATORS = ("ifft", "phase_slope")


def read_estimates(path):
    out = {"ifft": [], "phase_slope": []}
    for line in path.read_text(errors="replace").splitlines():
        if "Latest distance estimates" not in line:
            continue
        m = RE_EST.search(line)
        if not m:
            continue
        for k, v in zip(ESTIMATORS, (m[1], m[2])):
            try:
                x = float(v)
            except ValueError:
                continue
            if math.isfinite(x):
                out[k].append(x)
    return out


def linfit(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    b = my - a * mx
    res = [y - (a * x + b) for x, y in zip(xs, ys)]
    rmse = math.sqrt(sum(r * r for r in res) / len(res))
    return a, b, rmse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log_dir", nargs="?", default=Path(__file__).resolve().parent.parent / "data" / "raw")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()
    log_dir = Path(args.log_dir)
    out = (Path(args.out) if args.out
           else Path(__file__).resolve().parent / "results" / "distance_estimate_vs_distance.png")

    points = []  # (true_m, pos, estimator, median_m, sd_m, n, file)
    for p in sorted(log_dir.glob("*.txt")):
        meta = parse_name(p.name)
        if not meta:
            continue
        est = read_estimates(p)
        d_m = meta[0] / 100
        for k in ESTIMATORS:
            if len(est[k]) >= 2:
                points.append((d_m, meta[1], k, st.median(est[k]), st.stdev(est[k]),
                               len(est[k]), p.name))

    print(f"{'true':>5} {'pos':>3} {'estim':>11} {'median':>6} {'bias':>6} {'sd':>5} {'n':>3}  file")
    for d, pos, k, med, sd, n, name in sorted(points):
        print(f"{d:5.2f} {pos:3d} {k:>11} {med:6.2f} {med - d:+6.2f} {sd:5.2f} {n:3d}  {name}")

    print("\nLinear fit per position (all files): d_est = a * d_true + b")
    print(f"{'estim':>11} {'pos':>4} {'a':>6} {'b (m)':>6} {'mean bias':>9} {'rmse':>5}")
    for k in ESTIMATORS:
        for pos in sorted({p[1] for p in points}) + ["all"]:
            pts = [p for p in points if p[2] == k and (pos == "all" or p[1] == pos)]
            xs, ys = [p[0] for p in pts], [p[3] for p in pts]
            a, b, rmse = linfit(xs, ys)
            bias = st.mean(y - x for x, y in zip(xs, ys))
            print(f"{k:>11} {str(pos):>4} {a:6.2f} {b:+6.2f} {bias:+9.2f} {rmse:5.2f}")

    plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True)
    dists = sorted({p[0] for p in points})
    lo, hi = min(dists) - 0.06, max(dists) + 0.12

    for ax, k in zip(axes, ESTIMATORS):
        ax.plot([lo, hi], [lo, hi], color="#9c9c9c", lw=1.5, ls="--", zorder=1)
        ax.annotate("estimation parfaite (y = x)", xy=(hi, hi), xytext=(-4, 4),
                    textcoords="offset points", ha="right", color=TEXT2, fontsize=8.5)
        for pos in sorted({p[1] for p in points}):
            pts = [p for p in points if p[1] == pos and p[2] == k]
            dx = DODGE_CM[pos] / 100
            by_d = defaultdict(list)
            for p in pts:
                by_d[p[0]].append(p[3])
            ld = sorted(by_d)
            ax.plot([d + dx for d in ld], [st.mean(by_d[d]) for d in ld], color=COLORS[pos],
                    lw=2, zorder=2)
            ax.errorbar([p[0] + dx for p in pts], [p[3] for p in pts],
                        yerr=[p[4] for p in pts], fmt=MARKERS[pos], ms=8, color=COLORS[pos],
                        mec="white", mew=2, elinewidth=1.2, capsize=3, zorder=3,
                        label=f"pos{pos}")
            ax.annotate(f"pos{pos}", xy=(ld[-1] + dx, st.mean(by_d[ld[-1]])), xytext=(8, 0),
                        textcoords="offset points", va="center", color=TEXT, fontsize=9)
        ax.set_title(f"Estimateur {k}", fontsize=10, color=TEXT, loc="left")
        ax.set_xlabel("distance réelle (m)")
        ax.set_xticks(dists)
        ax.set_xlim(lo, hi)
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
    axes[0].set_ylabel("distance estimée, médiane (m)")
    axes[0].legend(loc="upper left", frameon=False, fontsize=9)
    fig.suptitle("Distance estimée par le sample ras_initiator en fonction de la distance "
                 "réelle — barres = ±1 écart-type", fontsize=11, color=TEXT, x=0.01, ha="left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
