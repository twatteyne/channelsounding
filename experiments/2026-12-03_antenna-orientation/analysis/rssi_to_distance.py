#!/usr/bin/env python3
"""Distance from RSSI (log-distance path loss model), compared with CS estimates.

Model:  RSSI(d) = A - 10 * n * log10(d / 1 m)   =>   d = 10 ** ((A - RSSI) / (10 * n))
RSSI used per file: median of (rssi_init + rssi_refl) / 2 over the PWR lines.

Three variants:
  fs   : theory, free space, A = TX(0 dBm) - FSPL(1 m, 2.44 GHz) = -40.2 dBm, n = 2,
         no calibration.
  cal1m: n = 2, A = mean RSSI measured at 1 m (one-point calibration).
  fit  : A and n fitted by least squares, leave-one-out (the file being estimated is
         excluded from the fit, so the error is not optimistic).

Usage: python rssi_to_distance.py [raw_dir] [-o out.png]
(default: ../data/raw -> results/)
"""
import argparse
import math
import statistics as st
from pathlib import Path

import matplotlib.pyplot as plt

from plot_distance_estimate import read_estimates
from plot_rssi_distance import COLORS, DODGE_CM, MARKERS, parse_name, read_pwr

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
A_FS = -20 * math.log10(4 * math.pi * 2.44e9 / 299792458.0)  # 0 dBm TX, 0 dBi, at 1 m


def dist(rssi, a, n):
    return 10 ** ((a - rssi) / (10 * n))


def fit(points):
    """Least squares on RSSI = A + n * x with x = -10 log10(d)."""
    xs = [-10 * math.log10(p["d"]) for p in points]
    ys = [p["rssi"] for p in points]
    mx, my = st.mean(xs), st.mean(ys)
    n = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - n * mx, n


def errors(pairs):
    e = [est - d for d, est in pairs]
    return (st.mean(e), st.mean(abs(x) for x in e), math.sqrt(st.mean(x * x for x in e)),
            max(abs(x) for x in e))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log_dir", nargs="?", default=Path(__file__).resolve().parent.parent / "data" / "raw")
    ap.add_argument("-o", "--out", default=None)
    args = ap.parse_args()
    out = (Path(args.out) if args.out
           else Path(__file__).resolve().parent / "results" / "rssi_distance_vs_distance.png")

    pts = []
    for p in sorted(Path(args.log_dir).glob("*.txt")):
        meta = parse_name(p.name)
        if not meta:
            continue
        rows = read_pwr(p)
        if len(rows) < 2:
            continue
        rssi = st.median([(r[2] + r[3]) / 2 for r in rows])
        est = read_estimates(p)
        pts.append({"d": meta[0] / 100, "pos": meta[1], "rssi": rssi, "file": p.name,
                    "ifft": st.median(est["ifft"]) if est["ifft"] else math.nan,
                    "phase_slope": st.median(est["phase_slope"]) if est["phase_slope"]
                    else math.nan})

    a_1m = st.mean(p["rssi"] for p in pts if abs(p["d"] - 1.0) < 1e-6)
    a_all, n_all = fit(pts)
    for p in pts:
        a, n = fit([q for q in pts if q is not p])
        p["fs"] = dist(p["rssi"], A_FS, 2.0)
        p["cal1m"] = dist(p["rssi"], a_1m, 2.0)
        p["fit"] = dist(p["rssi"], a, n)
        p["n_loo"] = n

    print(f"Free space : A = {A_FS:.2f} dBm, n = 2")
    print(f"Cal. 1 m   : A = {a_1m:.2f} dBm, n = 2")
    print(f"Fit (all)  : A = {a_all:.2f} dBm, n = {n_all:.2f}   (leave-one-out used below)\n")
    print(f"{'true':>4} {'pos':>3} {'rssi':>6} | {'fs':>5} {'cal1m':>5} {'fit':>5} | "
          f"{'ifft':>5} {'phase':>5}  file")
    for p in sorted(pts, key=lambda q: (q["d"], q["pos"])):
        print(f"{p['d']:4.2f} {p['pos']:3d} {p['rssi']:6.2f} | {p['fs']:5.2f} {p['cal1m']:5.2f} "
              f"{p['fit']:5.2f} | {p['ifft']:5.2f} {p['phase_slope']:5.2f}  {p['file']}")

    methods = [("fs", "RSSI espace libre (sans calibration)"),
               ("cal1m", "RSSI n = 2, calibré à 1 m"),
               ("fit", "RSSI A et n ajustés (leave-one-out)"),
               ("ifft", "CS ifft (brut)"),
               ("phase_slope", "CS phase_slope (brut)")]
    print(f"\n{'method':>12} {'bias':>6} {'MAE':>5} {'RMSE':>5} {'max':>5}  (m)")
    for k, label in methods:
        b, mae, rmse, mx = errors([(p["d"], p[k]) for p in pts if not math.isnan(p[k])])
        print(f"{k:>12} {b:+6.2f} {mae:5.2f} {rmse:5.2f} {mx:5.2f}  {label}")
    # CS with its mean bias removed (same in-sample correction for a fair comparison)
    for k in ("ifft", "phase_slope"):
        bias = st.mean(p[k] - p["d"] for p in pts)
        b, mae, rmse, mx = errors([(p["d"], p[k] - bias) for p in pts])
        print(f"{k + '-bias':>12} {b:+6.2f} {mae:5.2f} {rmse:5.2f} {mx:5.2f}  "
              f"CS {k} minus its mean bias ({bias:+.2f} m)")

    # Figure
    plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2})
    panels = [("fs", "Espace libre, sans calibration (A = −40,2 dBm, n = 2)"),
              ("cal1m", f"Calibré à 1 m (A = {a_1m:.1f} dBm, n = 2)"),
              ("fit", f"A et n ajustés, leave-one-out (n ≈ {n_all:.1f})")]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.8), sharey=True)
    dists = sorted({p["d"] for p in pts})
    lo, hi = min(dists) - 0.06, max(dists) + 0.12
    for ax, (k, title) in zip(axes, panels):
        ax.plot([lo, hi], [lo, hi], color="#9c9c9c", lw=1.5, ls="--", zorder=1)
        ax.annotate("y = x", xy=(hi, hi), xytext=(-4, 4), textcoords="offset points",
                    ha="right", color=TEXT2, fontsize=8.5)
        for pos in sorted({p["pos"] for p in pts}):
            pp = [p for p in pts if p["pos"] == pos]
            dx = DODGE_CM[pos] / 100
            ld = sorted({p["d"] for p in pp})
            mean_at = {d: st.mean(p[k] for p in pp if p["d"] == d) for d in ld}
            ax.plot([d + dx for d in ld], [mean_at[d] for d in ld], color=COLORS[pos], lw=2,
                    zorder=2)
            ax.plot([p["d"] + dx for p in pp], [p[k] for p in pp], MARKERS[pos], ms=8,
                    color=COLORS[pos], mec="white", mew=2, zorder=3, label=f"pos{pos}")
            ax.annotate(f"pos{pos}", xy=(ld[-1] + dx, mean_at[ld[-1]]), xytext=(8, 0),
                        textcoords="offset points", va="center", color=TEXT, fontsize=9)
        _, mae, rmse, _ = errors([(p["d"], p[k]) for p in pts])
        ax.set_title(f"{title}\nMAE {mae:.2f} m, RMSE {rmse:.2f} m", fontsize=9.5,
                     color=TEXT, loc="left")
        ax.set_xlabel("distance réelle (m)")
        ax.set_xticks(dists)
        ax.set_xlim(lo, hi)
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
    axes[0].set_ylabel("distance estimée depuis le RSSI (m)")
    axes[0].legend(loc="upper left", frameon=False, fontsize=9)
    fig.suptitle("Distance calculée à partir du RSSI (modèle log-distance) en fonction de la "
                 "distance réelle", fontsize=11, color=TEXT, x=0.01, ha="left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
