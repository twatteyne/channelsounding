#!/usr/bin/env python3
"""RSSI versus true distance, one curve per position.

Reads the PWR lines of the raw logs named "YYYYMMDD-HHMMSS_dXXXcm_posN.txt":
  PWR;counter;tx_dbm;rssi_init_dbm;rssi_refl_dbm;path_loss_db;n_init;n_refl
For each file: median and standard deviation of the RSSI of each side.
Repeated measurements (same distance and position) are shown as separate points;
the line goes through their mean.

Usage: python plot_rssi_distance.py [raw_dir] [-o out.png]
(default: ../data/raw -> results/)
"""
import argparse
import math
import re
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

# Validated categorical palette (light surface), fixed order: pos1, pos2, pos3.
COLORS = {1: "#257de0", 2: "#f47230", 3: "#00b894"}
MARKERS = {1: "o", 2: "s", 3: "^"}  # secondary encoding, not color alone
DODGE_CM = {1: -1.5, 2: 0.0, 3: 1.5}  # small x offset so positions do not overlap
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
FREQ_HZ = 2.44e9


def parse_name(name):
    m_pos = re.search(r"pos\s*(\d)", name)
    m_cm = re.search(r"(\d+)\s*cm", name)
    m_m = re.search(r"\b(\d+(?:\.\d+)?)\s*m[_ \-]", name)
    if not m_pos or not (m_cm or m_m):
        return None
    dist_cm = float(m_cm[1]) if m_cm else float(m_m[1]) * 100
    return dist_cm, int(m_pos[1])


def read_pwr(path):
    rows = []
    for line in path.read_text(errors="replace").splitlines():
        i = line.find("PWR;")
        if i < 0:
            continue
        f = line[i + 4:].strip().split(";")
        if len(f) != 7:
            continue
        try:
            rows.append([float(x) for x in f])
        except ValueError:
            continue
    return rows


def fspl_rssi(d_m, tx_dbm=0.0):
    """RSSI in free space with 0 dBi antennas."""
    return tx_dbm - 20 * math.log10(4 * math.pi * d_m * FREQ_HZ / 299792458.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log_dir", nargs="?", default=Path(__file__).resolve().parent.parent / "data" / "raw")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()
    log_dir = Path(args.log_dir)
    out = Path(args.out) if args.out else Path(__file__).resolve().parent / "results" / "rssi_vs_distance.png"

    points = []  # (dist_cm, pos, side, median, sd, n, file)
    for p in sorted(log_dir.glob("*.txt")):
        meta = parse_name(p.name)
        if not meta:
            continue
        rows = read_pwr(p)
        if len(rows) < 2:
            continue
        d, pos = meta
        for side, col in (("init", 2), ("refl", 3)):
            v = [r[col] for r in rows if not math.isnan(r[col])]
            points.append((d, pos, side, st.median(v), st.stdev(v), len(v), p.name))

    print(f"{'dist':>5} {'pos':>3} {'side':>4} {'median':>7} {'sd':>5} {'n':>3}  file")
    for d, pos, side, med, sd, n, name in sorted(points):
        print(f"{d:5.0f} {pos:3d} {side:>4} {med:7.2f} {sd:5.2f} {n:3d}  {name}")

    plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    titles = {"init": "RSSI reçu par l'initiateur (réflecteur → initiateur)",
              "refl": "RSSI reçu par le réflecteur (initiateur → réflecteur)"}

    dists = sorted({p[0] for p in points})
    xs = [min(dists) - 5 + i for i in range(int(max(dists) - min(dists)) + 11)]

    for ax, side in zip(axes, ("init", "refl")):
        ax.plot(xs, [fspl_rssi(x / 100) for x in xs], color="#9c9c9c", lw=1.5, ls="--",
                zorder=1)
        ax.annotate("espace libre (0 dBm, 0 dBi)", xy=(xs[0], fspl_rssi(xs[0] / 100)),
                    xytext=(2, 6), textcoords="offset points", ha="left", rotation=-8,
                    rotation_mode="anchor", color=TEXT2, fontsize=8.5)
        for pos in sorted({p[1] for p in points}):
            pts = [p for p in points if p[1] == pos and p[2] == side]
            by_d = defaultdict(list)
            for p in pts:
                by_d[p[0]].append(p[3])
            ld = sorted(by_d)
            dx = DODGE_CM[pos]
            ax.plot([d + dx for d in ld], [st.mean(by_d[d]) for d in ld], color=COLORS[pos],
                    lw=2, zorder=2)
            ax.errorbar([p[0] + dx for p in pts], [p[3] for p in pts], yerr=[p[4] for p in pts],
                        fmt=MARKERS[pos], ms=8, color=COLORS[pos], mec="white", mew=2,
                        elinewidth=1.2, capsize=3, zorder=3, label=f"pos{pos}")
            # direct label at the right end of each curve
            ax.annotate(f"pos{pos}", xy=(ld[-1] + dx, st.mean(by_d[ld[-1]])), xytext=(8, 0),
                        textcoords="offset points", va="center", color=TEXT, fontsize=9)
        ax.set_title(titles[side], fontsize=10, color=TEXT, loc="left")
        ax.set_xlabel("distance réelle (cm)")
        ax.set_xticks(dists)
        ax.set_xlim(min(dists) - 6, max(dists) + 12)
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
    axes[0].set_ylabel("RSSI médian (dBm)")
    axes[0].legend(loc="lower left", frameon=False, fontsize=9)
    fig.suptitle("RSSI Channel Sounding (paquets mode 0) en fonction de la distance — "
                 "TX 0 dBm, barres = ±1 écart-type", fontsize=11, color=TEXT, x=0.01, ha="left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
