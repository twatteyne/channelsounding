#!/usr/bin/env python3
"""Step 5d: compare the measurements of 2026-12-10 and 2026-12-11 with the simulation of protocol v2.

Simulation values: analysis/simulation_reference.csv, typed from the report « Simulation de votre
protocole v2 » (7-8 Dec 2026, Wasmiot simulator, cards on edge at 1.30 m, asphalt approximated by
concrete, 8 placements, 220 procedures per run); the `section` column points to the report.
For triplet_delta, value / value_max are the two steps of the triplet (+0.20 m each).

Measured counterparts are computed from results/*.csv (steps 5a-5c). Differences of setup that
weigh on the comparison: orientation and ground-truth reference points of 2026-12-10 are not
documented; the 3 runs of a cell are consecutive (no re-installation), unlike the simulated
placements. Separate analysis, not used in the paper.
Writes results/simulation/sim_comparison.csv and results/simulation/sim_comparison.md.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import EXP, RAW, RESULTS

SIM = EXP / "analysis" / "simulation_reference.csv"
OUT = RESULTS / "simulation"


def rng(s: pd.Series, fmt: str = "{:.2f}") -> str:
    return f"{fmt.format(s.min())} to {fmt.format(s.max())}"


def main() -> None:
    sim = pd.read_csv(SIM)
    cells = pd.read_csv(RESULTS / "cell_metrics.csv")
    runs = pd.read_csv(RESULTS / "run_metrics.csv")
    pair = pd.read_csv(RESULTS / "paired_emulation.csv")
    proc = pd.read_csv(RESULTS / "procedures.csv")
    efit = pd.read_csv(RESULTS / "energy_fit.csv").set_index("quantity")
    eruns = pd.read_csv(RESULTS / "energy_runs.csv")
    cal = pd.read_csv(RESULTS / "calibration.csv").set_index("estimator")

    fw = cells[(cells.emulated == 0)]
    c72 = fw[(fw.subset == "C72") & (fw.estimator == "ifft")].set_index("distance_m")
    r72 = runs[(runs.subset == "C72") & (runs.emulated == 0) & (runs.estimator == "ifft")]
    out = []

    def add(item, condition, simulated, measured, note=""):
        out.append({"item": item, "condition": condition, "simulation": simulated,
                    "measurement": measured, "note": note})

    def sv(item, cond=None):
        s = sim[sim.item == item]
        if cond is not None:
            s = s[s.condition == cond]
        return s

    # 1. raw offsets
    add("raw offset, cs_de IFFT", "C72, 1.0 m", f"{sv('raw_offset_ifft', 'C72 d=1.0 m').value.iloc[0]:.2f} m",
        f"{cal.loc['ifft', 'offset_1m_m']:.2f} m", "depends on the ground-truth reference points")
    add("raw offset, cs_de IFFT", "C72, 20.0 m", f"{sv('raw_offset_ifft', 'C72 d=20.0 m').value.iloc[0]:.2f} m",
        f"{c72.loc[20.0, 'median_e']:.2f} m", "")
    # 2. calibrated bias per distance
    b = sv("bias_cal1m_ifft").copy()
    b["d"] = b.condition.str.extract(r"d=([\d.]+)").astype(float)
    b = b[b.d.isin(c72.index)]                      # distances both simulated and measured
    meas = c72.median_e_cal_1m.reindex(b.d.values).values
    diff = meas - b.value.values
    add("bias after 1 m calibration, IFFT", f"C72, the {len(b)} simulated and measured distances",
        f"{b.value.min():+.2f} to {b.value.max():+.2f} m",
        f"{np.nanmin(meas):+.2f} to {np.nanmax(meas):+.2f} m",
        f"measured - simulated: median {np.nanmedian(diff):+.2f} m; "
        f"outside +/-0.2 m at {', '.join(f'{d:g}' for d, x in zip(b.d, diff) if abs(x) > 0.2)} m")
    # 3. dispersion
    add("within-run dispersion (robust sigma), IFFT", "C72, 0 dBm", "0.03 m",
        f"{rng(c72.within_robust_sd)} m (median {c72.within_robust_sd.median():.2f})",
        "per-procedure IFFT values sit on the 0.293 m bins of the 512-point IFFT")
    sl = fw[(fw.subset == "C72") & (fw.estimator == "slope")]
    add("within-run dispersion (robust sigma), LS slope", "C72, 0 dBm", "0.03 m",
        f"{rng(sl.within_robust_sd)} m (median {sl.within_robust_sd.median():.2f})", "")
    bs = sv("between_sd_ifft").copy()
    bs["d"] = bs.condition.str.extract(r"d=([\d.]+)").astype(float)
    near = c72.median_e_between_sd.reindex([0.8, 1.0, 1.2, 2.0]).dropna()
    far = c72.median_e_between_sd.reindex([10.0, 15.0, 19.8, 20.0, 20.2]).dropna()
    add("between-run sd of run medians, IFFT", "C72, 0.8-2 m",
        f"{bs[bs.d <= 2].value.min():.2f} to {bs[bs.d <= 2].value.max():.2f} m (placements)",
        f"{rng(near)} m (consecutive runs)", "simulated placements include set-up errors")
    add("between-run sd of run medians, IFFT", "C72, 10-20.2 m",
        f"{bs[bs.d >= 10].value.min():.2f} to {bs[bs.d >= 10].value.max():.2f} m", f"{rng(far)} m", "")
    # 4. channel reduction (paired emulation)
    p_if = pair[pair.estimator == "ifft"]
    for sub in ("C54", "C36"):
        x = p_if[p_if.subset == sub]
        add(f"bias change {sub} - C72 (paired), IFFT", f"same procedures, {p_if.run.nunique()} C72 runs",
            "0.00 to 0.01 m", f"median {x.median_de.median():+.3f} m, max |.| {x.median_de.abs().max():.3f} m", "")
    x = p_if[p_if.subset == "C36"]
    add("sigma ratio C36 / C72 (paired), IFFT", f"{p_if.run.nunique()} C72 runs", "1.00 to 1.07",
        f"median {x.sd_ratio.median():.2f} (P10-P90 {x.sd_ratio.quantile(.1):.2f}-{x.sd_ratio.quantile(.9):.2f})", "")
    ps36 = proc[(proc.subset == "C36") & (proc.emulated == 0)].phase_slope_m
    add("cs_de phase slope = 0", "C36 firmware", "100 % of procedures",
        f"{(ps36.fillna(-1) == 0).mean() * 100:.0f} % of procedures", "")
    x = pair[(pair.estimator == "phase_slope") & (pair.subset == "C54")]
    add("phase slope sigma ratio C54 / C72", "paired", "4 to 5", f"median {x.sd_ratio.median():.2f}", "")
    x = p_if[p_if.subset == "C36sb"]
    add("C36-sb shift, cs_de IFFT", "paired", "-1.6 to -1.3 m",
        f"median {x.median_de.median():+.2f} m ({rng(x.median_de)} m)", "cs_de artefact, not multipath")
    x = pair[(pair.estimator == "slope") & (pair.subset == "C36sb")]
    add("C36-sb shift, LS slope", "paired", "-0.07 to +0.14 m",
        f"median {x.median_de.median():+.2f} m ({rng(x.median_de)} m)", "")
    add("C36-sb sigma ratio, LS slope", "paired", "1.33", f"median {x.sd_ratio.median():.2f}", "")
    # 5. RSSI
    for d in (1.0, 5.0, 10.0, 20.0):
        s = sv("rssi", f"d={d:.1f} m").value.iloc[0]
        m = c72.rssi_init_dbm.get(d)
        add("received level (initiator RSSI)", f"{d:g} m, C72", f"{s:.0f} dBm", f"{m:.0f} dBm",
            f"measured - simulated {m - s:+.0f} dB")
    # 6. triplets (Delta of run medians, mean over configurations, firmware runs)
    allc = fw[fw.estimator == "ifft"].groupby("distance_m").median_e.mean()
    for (a, b_, c), cond in [((19.8, 20.0, 20.2), "19.8/20.0/20.2 m"),
                             ((0.8, 1.0, 1.2), "0.8/1.0/1.2 m")]:
        s = sv("triplet_delta", cond).iloc[0]
        d1 = 0.2 + allc[b_] - allc[a]
        d2 = 0.2 + allc[c] - allc[b_]
        add("estimated step for +0.20 m, IFFT", cond, f"{s.value:.2f} and {s.value_max:.2f} m",
            f"{d1:.2f} and {d2:.2f} m", "mean of run medians over 72/54/36 (firmware)")
    # 7. time and energy
    for n in (36, 54, 72):
        t = eruns[eruns.n_channels == n].t_burst_ms
        add("radio duration of a procedure", f"C{n}", f"{sv('t_air', f'C{n}').value.iloc[0]:.1f} ms (T_air model)",
            f"{t.median():.1f} ms (current burst > 4 mA)", "initiator current; threshold-dependent")
    add("duration per extra channel", "", "0.170 ms per mode-2 step",
        f"{efit.loc['t_burst_ms', 'slope_per_channel']:.3f} ms per channel (fit)",
        "sim note: 0.130 ms if the tone-extension slot is omitted")
    e = eruns.groupby("n_channels").e_proc_mj.median()
    for n, item in ((54, "C54"), (36, "C36")):
        add("energy saving vs C72", item, f"{sv('energy_gain_vs_c72', item).value.iloc[0] * 100:.0f} %",
            f"{(1 - e[n] / e[72]) * 100:.0f} %", "sim: reflector (Schex et al.); measured: initiator + console")
    add("fixed share of the energy per procedure", "C72", "16 %",
        f"{efit.loc['e_proc_mj', 'intercept_share_of_72'] * 100:.0f} %", "intercept of the linear fit")
    m = pd.read_csv(RAW / "manifest.csv")
    m = m[(m.role == "init") & (m.status == "ok")]
    span = (m.last_counter - m.first_counter + 1).sum()
    add("procedures received", f"0 dBm, {len(m)} runs", "93 % (imposed)",
        f"{m.n_pwr_lines.sum() / span * 100:.1f} % of emitted", "")

    res = pd.DataFrame(out)
    OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(OUT / "sim_comparison.csv", index=False)
    md = ["| Item | Condition | Simulation | Measurement (10/12) | Note |", "|---|---|---|---|---|"]
    md += [f"| {r.item} | {r.condition} | {r.simulation} | {r.measurement} | {r.note} |" for r in res.itertuples()]
    (OUT / "sim_comparison.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
