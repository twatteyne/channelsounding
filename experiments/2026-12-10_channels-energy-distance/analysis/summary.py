"""Precision, energy and timing tables and figures from results/runs.csv and results/procedures.csv.

Usage: python summary.py <results_dir>
"""
import re, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = Path(sys.argv[1])
runs = pd.read_csv(R / "runs.csv"); P = pd.read_csv(R / "procedures.csv"); ok = runs[runs.verdict.str.startswith("OK")]
P.loc[P.ch == 36, "nordic_phase_slope"] = np.nan   # cs_de phase slope needs adjacent channels: 0.00 at 36 channels (firmware too)
EST = {"slope": "Slope (LS, par procédure)", "fft": "FFT (par procédure)",
       "nordic_ifft": "Nordic IFFT (par procédure)", "nordic_phase_slope": "Nordic phase slope (par procédure, 54/72 seulement)"}
rows = []
def metr(x, d):
    e = x - d; return dict(n=len(x), bias=e.mean(), sigma=x.std(), mae=e.abs().mean(), rmse=np.sqrt((e**2).mean()), p90=e.abs().quantile(.9))
for (ch, d), g in P.groupby(["ch", "d_m"]):
    for col, name in EST.items():
        x = g[col].dropna()
        if len(x): rows.append(dict(ch=ch, d_m=d, est=name, **metr(x, d)))
M = pd.DataFrame(rows)
cal = []
for (ch, e), g in M.groupby(["ch", "est"]):
    for _, r in g.iterrows():
        off = g[g.d_m != r.d_m].bias.mean() if (g.d_m != r.d_m).any() else np.nan
        cal.append(dict(ch=ch, est=e, d_m=r.d_m, offset_cal=off, bias_cal=r.bias - off))
M = M.merge(pd.DataFrame(cal), on=["ch", "est", "d_m"])
M["rmse_cal"] = np.sqrt(M.bias_cal**2 + M.sigma**2)          # rmse after removing the LODO offset
M.to_csv(R / "precision_by_distance.csv", index=False)
core = M
S = core.groupby(["est", "ch"]).agg(distances=("d_m", "count"), n=("n", "sum"), biais_moy=("bias", "mean"),
        sigma_moy=("sigma", "mean"), mae=("mae", "mean"), rmse=("rmse", "mean"), rmse_cal=("rmse_cal", "mean"),
        biais_cal_max=("bias_cal", lambda s: s.abs().max())).round(3)
S.to_csv(R / "precision_summary.csv"); pd.set_option("display.width", 220)
print(S.to_string())
print("\nbiais par distance (m) :")
print(core.pivot_table(index=["est", "ch"], columns="d_m", values="bias").round(2).to_string())

# ---- figures (palette validated: #257de0, #f47230, #00b894)
C = {36: ("#257de0", "-", "o"), 54: ("#f47230", "--", "s"), 72: ("#00b894", ":", "^")}
fig, axs = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
for ax, est in zip(axs, ["Slope (LS, par procédure)", "Nordic IFFT (par procédure)", "Nordic phase slope (par procédure, 54/72 seulement)"]):
    for ch, (col, ls, mk) in C.items():
        g = M[(M.est == est) & (M.ch == ch)].sort_values("d_m")
        ax.errorbar(g.d_m, g.bias, yerr=g.sigma, color=col, ls=ls, marker=mk, ms=7, lw=2, capsize=3, label=f"{ch} canaux")
    ax.axhline(0, color="#9c9c9c", lw=1); ax.set_title(est.replace(" (par procédure", "\n(par procédure"), fontsize=10); ax.set_xlabel("distance déclarée (m)")
    ax.grid(axis="y", color="#e5e5e5"); ax.spines[["top", "right"]].set_visible(False)
axs[0].set_ylabel("erreur = estimation − déclarée (m)\nmoyenne ± écart-type"); axs[0].legend(frameon=False)
fig.tight_layout(); fig.savefig(R / "erreur_vs_distance.png", dpi=150)

E = ok.groupby("real_ch")[["E_radio_mJ", "E_uart_mJ", "E_fond_mJ", "E_proc_mJ", "t_radio_ms", "t_uart_ms", "t_fond_ms"]].mean()
fig, ax = plt.subplots(figsize=(6.5, 4))
x = np.arange(len(E)); bottom = np.zeros(len(E))
for col, lab, c, h in [("E_radio_mJ", "rafale radio (CS)", "#257de0", ""), ("E_uart_mJ", "plateau ~3 mA (sortie série)", "#f47230", "//"), ("E_fond_mJ", "fond", "#9c9c9c", "..")]:
    ax.bar(x, E[col], bottom=bottom, color=c, hatch=h, edgecolor="white", linewidth=2, width=0.55, label=lab)
    bottom += E[col].to_numpy()
for i, v in enumerate(E.E_proc_mJ): ax.text(i, v + 0.01, f"{v:.3f} mJ", ha="center", fontsize=10)
ax.set_xticks(x, [f"{int(c)} canaux" for c in E.index]); ax.set_ylabel("énergie par procédure (mJ), 1,8 V")
ax.set_title("Initiateur : énergie par procédure (moyenne des runs valides)", fontsize=10)
ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=9, loc="upper left")
fig.tight_layout(); fig.savefig(R / "energie_par_procedure.png", dpi=150)
print("\n", E.round(4).to_string())

# ---- v3 additions: counts, losses, RSSI, linear fit est = a*d + b (per-procedure)
print("\nruns valides par (d, canaux):"); print(ok.pivot_table(index="d_m", columns="real_ch", values="stem", aggfunc="count").fillna(0).astype(int).to_string())
print("\n% reçues (moyenne runs valides):"); print(ok.pivot_table(index="d_m", columns="real_ch", values="recv_pct").round(1).to_string())
print("\nénergie/procédure mJ par distance:"); print(ok.pivot_table(index="d_m", columns="real_ch", values="E_proc_mJ").round(3).to_string())
print("\nRSSI médian (dBm):"); print(P.groupby(["d_m", "ch"]).rssi.median().unstack().round(1).to_string())
print("\ntons non-HIGH (%):"); print((100 * P.groupby(["d_m", "ch"]).q_not_high.mean().unstack()).round(2).to_string())
print("\nfit est = a*d + b sur toutes les procédures :")
for col in EST:
    for ch, g in P.groupby("ch"):
        x = g.dropna(subset=[col])
        if len(x) < 10: continue
        a, b = np.polyfit(x.d_m, x[col], 1); res = x[col] - (a * x.d_m + b)
        print(f"  {col:20s} {ch}: a={a:.3f} b={b:+.2f} m  rmse_resid={np.sqrt((res**2).mean()):.2f} m")
print("\nRMSE par distance (brut / LODO):")
print(M.pivot_table(index=["est", "ch"], columns="d_m", values="rmse").round(2).to_string())
print(M.pivot_table(index=["est", "ch"], columns="d_m", values="rmse_cal").round(2).to_string())
print("\nsigma par distance:")
print(M.pivot_table(index=["est", "ch"], columns="d_m", values="sigma").round(2).to_string())

print("\nprécision par zone, hors 5,2 m (moyenne des distances) :")
Z = M[M.d_m != 5.2].copy(); Z["zone"] = np.where(Z.d_m <= 5.0, "0.8-5 m", "10-20 m")
Zs = Z.groupby(["est", "ch", "zone"]).agg(biais=("bias", "mean"), sigma=("sigma", "mean"), rmse=("rmse", "mean"), rmse_cal=("rmse_cal", "mean")).round(2)
Zs.to_csv(R / "precision_by_zone.csv"); print(Zs.to_string())
