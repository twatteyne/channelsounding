#!/usr/bin/env python3
"""Step 5a: distance estimates per procedure, from the trimmed data (N procedures per run).

Estimators (cs_estimators.py of experiments/2026-12-10_channels-energy-distance, a verbatim copy of
xiao_analyse/xiao_cs.py):
  ifft         exact port of Nordic cs_de IFFT (NFFT 512, HIGH-quality tones only)
  phase_slope  exact port of Nordic cs_de phase slope (needs adjacent channels: 0 in C36)
  slope        least-squares slope of the unwrapped phase ("Slope", all tones)

Subsets: every run gives its firmware configuration (emulated = 0). Every C72 run also gives
C54, C36 and C36-sb by keeping only their channels in the same procedures (emulated = 1):
C54 and C36 are the channel maps of the firmware, C36-sb the 36 lowest channels (2-22, 26-40).
Writes analysis/results/procedures.csv (one row per procedure and subset).
"""
from __future__ import annotations

import sys

import numpy as np

from common import CHANNEL_MAPS, EXP, RESULTS, TRIMMED, load_meta, log_day, read_csv, read_log, \
    validate, write_csv

sys.path.insert(0, str(EXP.parent / "2026-12-10_channels-energy-distance" / "analysis"))
import cs_estimators as xc  # noqa: E402

SUBSETS = {"C72": CHANNEL_MAPS[72], "C54": CHANNEL_MAPS[54], "C36": CHANNEL_MAPS[36],
           "C36sb": CHANNEL_MAPS[72][:36]}


def estimate(steps: np.ndarray) -> dict:
    ifft, ps, ok = xc.nordic(steps)
    g, mask = xc.channel_response(steps)
    return {"ifft_m": ifft, "phase_slope_m": ps, "slope_m": xc.est_slope(g, mask),
            "cs_de_quality_ok": int(ok)}


def main() -> None:
    rows = []
    for r in read_csv(TRIMMED / "manifest.csv"):
        stem, n = r["run"], int(r["n_channels"])
        log = read_log(TRIMMED / f"{stem}_init.txt", log_day(load_meta(stem)))
        validate(log, n)
        subsets = [(f"C{n}", 0)] + ([("C54", 1), ("C36", 1), ("C36sb", 1)] if n == 72 else [])
        for p in log.procedures:
            steps = np.array(p.iq, dtype=int)
            pwr = p.pwr
            base = {"run": stem, "distance_m": float(r["distance_m"]), "n_channels_fw": n,
                    "counter": p.counter, "rssi_init_dbm": float(pwr[2]),
                    "rssi_refl_dbm": float(pwr[3]),
                    "q_not_high": float(np.mean((steps[:, 0] != 0) | (steps[:, 1] != 0)))}
            for name, emulated in subsets:
                sub = steps[np.isin(steps[:, 2], SUBSETS[name])]
                rows.append({**base, "subset": name, "emulated": emulated,
                             "n_tones": len(sub), **estimate(sub)})
        print(f"{stem}: {len(log.procedures)} procedures", flush=True)
    fields = ["run", "distance_m", "n_channels_fw", "subset", "emulated", "counter", "n_tones",
              "rssi_init_dbm", "rssi_refl_dbm", "q_not_high", "cs_de_quality_ok", "ifft_m",
              "phase_slope_m", "slope_m"]
    for x in rows:
        for k in ("ifft_m", "phase_slope_m", "slope_m"):
            x[k] = "" if x[k] is None or not np.isfinite(x[k]) else f"{x[k]:.4f}"
    write_csv(RESULTS / "procedures.csv", rows, fields)
    print(f"{len(rows)} estimates written")


if __name__ == "__main__":
    main()
