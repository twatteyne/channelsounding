#!/usr/bin/env python3
"""Step 5c: mean current profile of one procedure, radio-burst duration and energy vs channels.

The trimmed LPM window of a run covers exactly the periods of its N procedures (100 ms each). The
current is folded over the procedure period (best period searched within +/-0.2 ms of 100 ms)
to get the mean profile of one procedure (0.1 ms bins). The profile is aligned on the start of
the radio burst (first rise above THRESH_MA after >= 2 ms below it).

Per run: radio-burst duration (extent of the cluster of samples above THRESH_MA, segments less
than 1 ms apart merged; same with 5 mA for sensitivity), energy of the burst, energy of the whole period (= energy per procedure, trimmed/manifest.csv).
Linear fits over the runs: E_proc = a + b * N_channels and T_burst = a + b * N_channels.

Phases of one procedure period (phases(), per run, on the aligned profile, energies in mJ).
All currents and energies are those of the INITIATOR (the LPM01A powered the initiator only);
the reflector's consumption is not measured:
- idle floor: median current between 1 ms after the CS burst and 19.5 ms (no radio, no console);
  e_idle = floor current over the whole period;
- cs: CS burst (initiator side of the tone exchange with the reflector), current above the floor;
- ras (with its start and end times after the CS burst start, i.e. when the initiator has the
  reflector's data): from the connection event after the burst (~21.6 ms) to the end of the > 4 mA cluster
  that follows it: reception by the initiator of the reflector's step data (RAS), above the floor;
- conn: the other 4 connection events of the period (every 20 ms, ~1.6/41.6/61.6/81.6 ms after
  alignment), window [-2.0, +0.7] ms around the peak (the CPU wake-up ~1.7 ms before is included),
  current above the local baseline (median of the bins just before and after the window);
- console: UART output at 250000 baud, plateau ~3 mA after the RAS transfer, contiguous bins
  above floor + 1.5 mA (gaps < 1 ms merged), up to the next CS burst, above the floor;
- other: the rest (total - all the above).
At 72 channels the console does not end before the next CS burst: its duration is then modelled
from the bytes printed per procedure (trimmed log, text after " -> " + CRLF, 10 bits per byte)
and the console current during the overlap is moved from cs to console (console_overlap_ms).
For 36 and 54 channels the modelled duration is compared with the visible plateau (check).
Console backlog: when the console output of some procedures is not finished before the next one,
the idle window is not idle (floor > BACKLOG_FLOOR_MA, only seen at 72 channels); the phases of
these runs cannot be separated and they are left out of energy_phases_summary.csv (flag kept).
Outputs (analysis/results/): energy_runs.csv, energy_profile_mean.csv, energy_fit.csv,
energy_phases.csv (per run), energy_phases_summary.csv (median per configuration).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RESULTS, TRIMMED, load_meta

THRESH_MA = 4.0
MERGE_BINS = 10                 # 1 ms
BINS = 1000                      # 0.1 ms bins over 100 ms
BURST0 = 50                      # aligned: CS burst starts at bin 50 (5 ms)
CONSOLE_ABOVE_MA = 1.5           # console plateau: > floor + 1.5 mA (plateau ~2.6 mA above floor)
UART_BITS_PER_BYTE = 10          # 8N1
CE_PERIOD = 200                  # connection interval 20 ms
CE_WIN = (-20, 7)                # bins around a connection-event peak
BACKLOG_FLOOR_MA = 0.8           # idle window above this: console backlog, phases not separable


def fold(i_a: np.ndarray, fs: float) -> tuple[float, np.ndarray]:
    t = np.arange(len(i_a)) / fs
    best = (-1.0, 0.1, None)
    for p in np.arange(0.0998, 0.10021, 0.00001):
        b = ((t % p) / p * BINS).astype(int)
        prof = np.bincount(b, i_a, BINS) / np.maximum(np.bincount(b, minlength=BINS), 1)
        if prof.std() > best[0]:
            best = (prof.std(), p, prof)
    return best[1], best[2]


def burst_cluster(prof_ma: np.ndarray, thresh: float = THRESH_MA, gap: int = MERGE_BINS):
    """(start bin, length in bins) of the CS burst: segments above `thresh` merged when separated
    by less than `gap` bins, longest cluster kept (connection events every 20 ms are ~0.5 ms
    spikes and stay separate)."""
    above = prof_ma > thresh
    k0 = int(np.argmin(above)) if not above.all() else 0       # start from a bin below thresh
    a = np.roll(above, -k0)
    segs, st = [], None
    for k, v in enumerate(np.r_[a, False]):
        if v and st is None:
            st = k
        elif not v and st is not None:
            segs.append([st, k])
            st = None
    clusters = []
    for sg in segs:
        if clusters and sg[0] - clusters[-1][1] < gap:
            clusters[-1][1] = sg[1]
        else:
            clusters.append(sg)
    start, end = max(clusters, key=lambda c: c[1] - c[0])
    return (start + k0) % BINS, end - start


def console_bytes(stem: str) -> float:
    """Bytes sent on the UART per procedure (text after the PC time stamp + CRLF)."""
    n = 0
    with open(TRIMMED / f"{stem}_init.txt", encoding="utf-8", errors="replace") as f:
        lines = [ln.rstrip("\n").split(" -> ", 1) for ln in f]
    n = sum(len(x[1]) + 2 for x in lines if len(x) == 2)
    return n


def segments(mask: np.ndarray) -> list[list[int]]:
    segs, st = [], None
    for k, v in enumerate(np.r_[mask, False]):
        if v and st is None:
            st = k
        elif not v and st is not None:
            segs.append([st, k])
            st = None
    return segs


def phases(prof_ma: np.ndarray, n_burst: int, dt_ms: float, volt: float, baud: int,
           bytes_per_proc: float) -> dict:
    e = lambda x: volt * float(np.sum(x)) * dt_ms * 1e-3            # mA bins -> mJ
    b_end = BURST0 + n_burst
    assert 195 - (b_end + 10) >= 10, "no idle window after the burst"   # at least 1 ms
    floor = float(np.median(prof_ma[b_end + 10:195]))
    label = np.full(BINS, "other", dtype=object)
    label[BURST0:b_end] = "cs"
    # RAS: first rise after 20.5 ms, to the end of the > 4 mA cluster that starts there
    ras0 = 205 + int(np.argmax(prof_ma[205:260] > floor + 2.0))
    above = prof_ma > THRESH_MA
    segs = [sg for sg in segments(above) if sg[1] > ras0]
    ras1 = segs[0][1]
    for sg in segs[1:]:
        if sg[0] - ras1 < MERGE_BINS:
            ras1 = sg[1]
        else:
            break
    label[ras0:ras1] = "ras"
    peak_ras = ras0 + int(np.argmax(prof_ma[ras0:ras0 + 10]))
    # console: contiguous plateau after the RAS transfer, circular, up to the next CS burst
    con_end, last, k = ras1, ras1, ras1
    limit = BINS + BURST0                                           # unrolled index of next burst
    while k < limit:
        if prof_ma[k % BINS] > floor + CONSOLE_ABOVE_MA:
            last = k + 1
        elif k - last >= MERGE_BINS:
            break
        k += 1
    con_end = last
    reaches_burst = con_end >= limit - 1
    con_idx = np.arange(ras1, min(con_end, limit)) % BINS
    label[con_idx] = "console"
    i_con = float(np.median(prof_ma[con_idx])) - floor if len(con_idx) else 0.0
    t_con_visible = len(con_idx) * dt_ms
    # connection events (other than the one that opens the RAS transfer)
    e_conn, extra = 0.0, {"console": 0.0, "other": 0.0}
    for j in range(1, 5):
        p0 = (peak_ras + j * CE_PERIOD) % BINS
        sl = np.arange(p0 - 10, p0 + 10) % BINS
        pk = int(sl[np.argmax(prof_ma[sl])])
        win = np.arange(pk + CE_WIN[0], pk + CE_WIN[1]) % BINS
        around = np.r_[np.arange(pk + CE_WIN[0] - 12, pk + CE_WIN[0] - 2),
                       np.arange(pk + CE_WIN[1] + 2, pk + CE_WIN[1] + 12)] % BINS
        base = float(np.median(prof_ma[around]))
        under = label[win].copy()
        e_conn += e(prof_ma[win] - base)
        host = "console" if np.mean(under == "console") > 0.5 else "other"
        extra[host] += e(np.full(len(win), base - floor))
        label[win] = "conn"
    out = {
        "floor_ma": floor, "console_backlog": int(floor > BACKLOG_FLOOR_MA), "t_ras_ms": (ras1 - ras0) * dt_ms,
        "t_ras_start_after_burst_ms": (ras0 - BURST0) * dt_ms,   # from CS burst start
        "t_ras_end_after_burst_ms": (ras1 - BURST0) * dt_ms,     # reflector data received
        "t_console_visible_ms": t_con_visible,
        "console_excess_ma": i_con, "console_reaches_burst": int(reaches_burst),
        "t_console_model_ms": bytes_per_proc * UART_BITS_PER_BYTE / baud * 1e3,
        "e_total": e(prof_ma), "e_idle": e(np.full(BINS, floor)), "e_conn": e_conn,
    }
    for ph in ("cs", "ras", "console", "other"):
        out[f"e_{ph}"] = e(prof_ma[label == ph] - floor) + extra.get(ph, 0.0)
    overlap = max(0.0, out["t_console_model_ms"] - t_con_visible) if reaches_burst else 0.0
    overlap = min(overlap, n_burst * dt_ms)
    moved = volt * i_con * overlap * 1e-3
    out["console_overlap_ms"] = overlap
    out["e_cs_raw"] = out["e_cs"]
    out["e_cs"] -= moved
    out["e_console"] += moved
    out["e_exchange"] = out["e_cs"] + out["e_ras"] + out["e_conn"]
    return out


def align(prof_ma: np.ndarray) -> np.ndarray:
    start, _ = burst_cluster(prof_ma)
    return np.roll(prof_ma, -start + 50)                # burst starts at 5 ms


def main() -> None:
    man = pd.read_csv(TRIMMED / "manifest.csv")
    rows, profiles, phase_rows = [], [], []
    for _, r in man.iterrows():
        meta = load_meta(r.run)
        fs, volt = meta["lpm"]["freq_hz"], meta["lpm"]["volt_mv"] / 1000
        i_a = np.loadtxt(TRIMMED / f"{r.run}_lpm.csv", delimiter=",", skiprows=1)[:, 1]
        period, prof = fold(i_a, fs)
        prof_ma = align(prof * 1e3)
        dt_ms = period * 1e3 / BINS
        _, n_burst = burst_cluster(prof_ma)
        burst = np.zeros(BINS, bool)
        burst[50:50 + n_burst] = True                   # aligned: burst cluster from bin 50
        _, n5 = burst_cluster(prof_ma, 5.0)
        nbytes = console_bytes(r.run) / r.n_procedures
        ph = phases(prof_ma, n_burst, dt_ms, volt, meta["nrf_baud"], nbytes)
        phase_rows.append({"run": r.run, "distance_m": r.distance_m, "n_channels": r.n_channels,
                           "console_bytes_per_proc": nbytes, **ph})
        rows.append({
            "run": r.run, "distance_m": r.distance_m, "n_channels": r.n_channels,
            "period_ms": round(period * 1e3, 3),
            "t_burst_ms": n_burst * dt_ms, "t_burst_5ma_ms": n5 * dt_ms,
            "e_burst_mj": volt * prof_ma[burst].sum() * dt_ms * 1e-3,
            "e_proc_mj": r.energy_per_procedure_mj,
            "e_profile_mj": volt * prof_ma.sum() * dt_ms * 1e-3,
            "mean_current_ma": r.mean_current_ma,
        })
        profiles.append(pd.DataFrame({"n_channels": r.n_channels, "run": r.run,
                                      "t_ms": np.arange(BINS) * dt_ms, "i_ma": prof_ma}))
    runs = pd.DataFrame(rows)
    runs.round(5).to_csv(RESULTS / "energy_runs.csv", index=False)
    prof = pd.concat(profiles)
    prof["t_ms"] = prof.t_ms.round(1)
    mean = prof.groupby(["n_channels", "t_ms"]).i_ma.agg(["median", lambda s: s.quantile(0.1),
                                                          lambda s: s.quantile(0.9)])
    mean.columns = ["i_ma_median", "i_ma_p10", "i_ma_p90"]
    mean.reset_index().round(4).to_csv(RESULTS / "energy_profile_mean.csv", index=False)

    ph = pd.DataFrame(phase_rows)
    ph.round(5).to_csv(RESULTS / "energy_phases.csv", index=False)
    cols = ["e_total", "e_idle", "e_cs", "e_ras", "e_conn", "e_console", "e_other", "e_exchange",
            "e_cs_raw", "floor_ma", "t_ras_ms", "t_ras_start_after_burst_ms",
            "t_ras_end_after_burst_ms", "t_console_visible_ms", "t_console_model_ms",
            "console_overlap_ms", "console_excess_ma", "console_bytes_per_proc"]
    ok = ph[ph.console_backlog == 0]
    summ = ok.groupby("n_channels")[cols].median()
    summ.insert(0, "n_runs", ok.groupby("n_channels").size())
    summ.insert(1, "n_runs_backlog", ph.groupby("n_channels").console_backlog.sum())
    summ.round(5).to_csv(RESULTS / "energy_phases_summary.csv")
    print(summ.round(4).T.to_string())

    fits = []
    quantities = [(runs, c) for c in ("e_proc_mj", "e_burst_mj", "t_burst_ms", "t_burst_5ma_ms")]
    quantities += [(ok, c) for c in ("e_exchange", "e_cs", "e_ras", "e_conn", "e_console", "e_idle",
                                     "e_other")]                    # phases: backlog runs left out
    for df, col in quantities:
        b, a = np.polyfit(df.n_channels, df[col], 1)
        res = df[col] - (a + b * df.n_channels)
        fits.append({"quantity": col, "intercept": a, "slope_per_channel": b,
                     "residual_sd": res.std(), "value_36": a + 36 * b, "value_54": a + 54 * b,
                     "value_72": a + 72 * b, "intercept_share_of_72": a / (a + 72 * b)})
    fits = pd.DataFrame(fits)
    fits.round(5).to_csv(RESULTS / "energy_fit.csv", index=False)
    print(runs.groupby("n_channels")[["period_ms", "t_burst_ms", "t_burst_5ma_ms", "e_burst_mj",
                                      "e_proc_mj", "e_profile_mj"]].median().round(3).to_string())
    print(fits.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
