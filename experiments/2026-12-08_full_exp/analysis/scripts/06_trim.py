#!/usr/bin/env python3
"""Steps 4c-4e: trim every usable run to N consecutive valid procedures and the matching energy
window.

4c  trimmed/<stem>_init.txt: the original lines (I/Q, PWR, Latest, Nb steps, fragments) of the
    first N consecutive valid procedures after the last MODE line (first such block preceded by
    a procedure recorded after the last MODE line, so that t0 is a PWR line), copied byte for byte, from the
    first I/Q line of the first kept procedure to the last line before the next procedure.
4d  trimmed/<stem>_lpm.csv: the original lines of _lpm.csv with t0 <= t_s < t1, where
    t1 = host time of the PWR line of the last kept procedure and
    t0 = host time of the PWR line of the procedure before the first kept one, if that one is
         after the last MODE line (window = exactly the periods of the kept procedures);
         otherwise first I/Q line of the first kept procedure - 50 ms (flagged in t0_rule).
    Host time -> LPM time: t_s = line time - start_wall (meta.json).
4e  trimmed/manifest.csv: one row per run (counters, gaps, window, energy, sha256).

Energy: E = V * sum(I) * dt, V = 1.8 V, dt = 1/10 kHz (meta.json). The radio also runs the
procedures lost by the host (counter gaps), so the energy per procedure divides E by the number
of procedures emitted in the window (counter span); E / N is given too.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

from common import RAW, RESULTS, TRIMMED, load_meta, log_day, read_csv, read_log, sha256, \
    validate, write_csv

PERIOD_S = 0.100          # procedure interval 5 x connection interval 20 ms
FALLBACK_S = 0.050


def first_window(procs, n: int) -> int | None:
    """Index of the first procedure that starts n consecutive valid procedures, preferring a
    window preceded by a procedure recorded after the last MODE line (its PWR line gives t0)."""
    starts = []
    run = 0
    for k, p in enumerate(procs):
        run = run + 1 if p.valid else 0
        if run >= n:
            starts.append(k - n + 1)
    for k0 in starts:
        if k0 > 0 and procs[k0 - 1].after_last_mode:
            return k0
    return starts[0] if starts else None


def trim_run(r: dict, n_keep: int) -> dict:
    stem = r["run"]
    meta = load_meta(stem)
    n_ch = int(r["n_channels_detected"])
    log = read_log(RAW / r["file"], log_day(meta))
    validate(log, n_ch)
    procs = log.procedures
    k0 = first_window(procs, n_keep)
    if k0 is None:
        raise SystemExit(f"{stem}: no block of {n_keep} consecutive valid procedures")
    kept = procs[k0:k0 + n_keep]

    # 4c: original lines
    start = kept[0].first_line
    if not LINE_PREFIX(log.lines[start]):          # unstamped I/Q: keep the line before it
        start -= 1
    end = procs[k0 + n_keep].first_line - 1 if k0 + n_keep < len(procs) else len(log.lines) - 1
    TRIMMED.mkdir(parents=True, exist_ok=True)
    out_init = TRIMMED / f"{stem}_init.txt"
    out_init.write_text("\n".join(log.lines[start:end + 1]) + "\n")

    # 4d: energy window
    wall0 = datetime.fromisoformat(meta["start_wall"])
    prev = procs[k0 - 1] if k0 > 0 else None
    if prev is not None and prev.after_last_mode:
        t0_time, t0_rule = prev.pwr_time, "prev_pwr"
        n_emitted = kept[-1].counter - prev.counter
    else:
        t0_time, t0_rule = kept[0].first_time - timedelta(seconds=FALLBACK_S), "first_iq_minus_50ms"
        n_emitted = kept[-1].counter - kept[0].counter + 1
    t0 = (t0_time - wall0).total_seconds()
    t1 = (kept[-1].pwr_time - wall0).total_seconds()

    src_csv = RAW / f"{stem}_lpm.csv"
    lines = src_csv.read_text().splitlines()
    data = np.loadtxt(lines[1:], delimiter=",")
    sel = (data[:, 0] >= t0) & (data[:, 0] < t1)
    idx = np.flatnonzero(sel)
    out_csv = TRIMMED / f"{stem}_lpm.csv"
    out_csv.write_text("\n".join([lines[0]] + [lines[i + 1] for i in idx]) + "\n")

    volt = meta["lpm"]["volt_mv"] / 1000
    dt = 1 / meta["lpm"]["freq_hz"]
    e_j = volt * data[sel, 1].sum() * dt
    gaps = sum(b.counter - a.counter - 1 for a, b in zip(kept, kept[1:]))
    return {
        "run": stem, "distance_m": r["distance_m"], "n_channels": n_ch, "n_procedures": n_keep,
        "first_index_in_file": k0, "first_counter": kept[0].counter,
        "last_counter": kept[-1].counter, "counter_gaps": gaps, "n_emitted_in_window": n_emitted,
        "t0_rule": t0_rule, "t0_s": f"{t0:.4f}", "t1_s": f"{t1:.4f}",
        "window_s": f"{t1 - t0:.4f}", "window_over_expected": f"{(t1 - t0) / (n_emitted * PERIOD_S):.4f}",
        "lpm_samples": int(sel.sum()), "mean_current_ma": f"{data[sel, 1].mean() * 1e3:.4f}",
        "energy_mj": f"{e_j * 1e3:.4f}",
        "energy_per_procedure_mj": f"{e_j * 1e3 / n_emitted:.5f}",
        "energy_per_kept_procedure_mj": f"{e_j * 1e3 / n_keep:.5f}",
        "sha256_src_init": sha256(RAW / r["file"]), "sha256_src_lpm_csv": sha256(src_csv),
        "sha256_init": sha256(out_init), "sha256_lpm_csv": sha256(out_csv),
    }


def LINE_PREFIX(line: str) -> bool:
    return len(line) > 16 and line[2] == ":" and line[12:16] == " -> "


def check(rows: list[dict], n_keep: int) -> None:
    """Re-read every trimmed log: exactly n_keep procedures, all valid, same counters."""
    for row in rows:
        stem = row["run"]
        log = read_log(TRIMMED / f"{stem}_init.txt", log_day(load_meta(stem)))
        validate(log, int(row["n_channels"]))
        procs = log.procedures
        assert len(procs) == n_keep and all(p.valid for p in procs), stem
        assert (procs[0].counter, procs[-1].counter) == (row["first_counter"], row["last_counter"])


def main() -> None:
    n_keep = int(next(l for l in (RESULTS / "N_choice.txt").read_text().splitlines()
                      if l.startswith("N = ")).split()[2])
    kept = {r["run"] for r in read_csv(RESULTS / "valid_procedures.csv") if r["kept"] == "1"}
    runs = [r for r in read_csv(RAW / "manifest.csv")
            if r["role"] == "init" and r["status"] == "ok" and r["run"] in kept]
    rows = [trim_run(r, n_keep) for r in runs]
    write_csv(TRIMMED / "manifest.csv", rows)
    check(rows, n_keep)
    # trimmed files of runs no longer analysed (moved to raw/autres/ or left out): moved, not deleted
    names = {f"{r['run']}{suf}" for r in rows for suf in ("_init.txt", "_lpm.csv")}
    stale = [f for f in TRIMMED.iterdir() if f.is_file() and f.name != "manifest.csv"
             and f.name not in names]
    if stale:
        (TRIMMED / "autres").mkdir(exist_ok=True)
        for f in stale:
            f.rename(TRIMMED / "autres" / f.name)
        print(f"{len(stale)} trimmed files of runs no longer analysed moved to trimmed/autres/")

    ratio = np.array([float(x["window_over_expected"]) for x in rows])
    print(f"{len(rows)} runs trimmed to N = {n_keep} procedures (re-read: all valid)")
    print(f"window / (emitted x 100 ms): min {ratio.min():.3f}, max {ratio.max():.3f}; "
          f"outside +/-5 %: {int((abs(ratio - 1) > 0.05).sum())}")
    print(f"t0 fallback (first I/Q - 50 ms): {sum(x['t0_rule'] != 'prev_pwr' for x in rows)} runs; "
          f"runs with counter gaps: {sum(x['counter_gaps'] > 0 for x in rows)}")
    for n in (36, 54, 72):
        e = np.array([float(x["energy_per_procedure_mj"]) for x in rows if x["n_channels"] == n])
        print(f"{n} ch: {len(e)} runs, energy/procedure median {np.median(e):.3f} mJ "
              f"[{e.min():.3f}, {e.max():.3f}]")


if __name__ == "__main__":
    main()
