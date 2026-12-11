#!/usr/bin/env python3
"""Step 2: completeness of the campaign (2026-12-10, and 2026-12-11 for 4.9 to 5.2 m).

Grid: 14 distances x 3 channel configurations (72, 54, 36) x 3 runs targeted.
For each cell: usable runs (status ok, channel count read in the log), unreadable runs present,
runs deleted by the team (in an acq.py manifest but neither in raw/ nor in raw/autres/, with their
hand-typed label), runs moved to raw/autres/ (exclusion_log.csv), and status `complete`
(>= 3 usable) or `incomplete`.
Writes analysis/results/completeness.csv and prints a Markdown table.
"""
from __future__ import annotations

import sys

from common import CONFIGS, DISTANCES_CM, RAW, RESULTS, RUNS_TARGET, read_csv, write_csv


def main() -> None:
    manifest = [r for r in read_csv(RAW / "manifest.csv") if r["role"] == "init"]
    present = {r["run"] for r in manifest}
    excluded = read_csv(RAW / "exclusion_log.csv") if (RAW / "exclusion_log.csv").exists() else []
    # a run is identified by its start time: labels may have been changed (by hand or 01_relabel)
    present_times = {s[:15] for s in present} | {r["run"][:15] for r in excluded}
    deleted = []
    acq = read_csv(RAW / "manifest_acq_original.csv")
    if (RAW / "manifest_acq_20261211.csv").exists():
        acq += read_csv(RAW / "manifest_acq_20261211.csv")
    for r in acq:
        stem = r["file"][: -len("_init.txt")] if r["file"].endswith("_init.txt") else None
        if stem and stem[:15] not in present_times:
            deleted.append(r)

    rows = []
    for d in DISTANCES_CM:
        for n in CONFIGS:
            ok = [r["run"] for r in manifest if round(float(r["distance_m"]) * 100) == d
                  and r["status"] == "ok" and r["n_channels_detected"] == str(n)]
            rej = [r["run"] for r in manifest if round(float(r["distance_m"]) * 100) == d
                   and r["status"] != "ok" and r["n_channels_label"] == str(n)]
            dele = [r["file"][:15] for r in deleted if round(float(r["distance_m"]) * 100) == d
                    and r["variant"].startswith(f"c{n}_")]
            exc = [r["run"][:15] for r in excluded if round(float(r["distance_m"]) * 100) == d
                   and r["n_channels"] == str(n)]
            rows.append({
                "distance_m": d / 100, "n_channels": n, "n_usable": len(ok),
                "n_unreadable_present": len(rej), "n_deleted_known": len(dele),
                "n_excluded": len(exc),
                "status": "complete" if len(ok) >= RUNS_TARGET else "incomplete",
                "usable_runs": " ".join(s[:15] for s in ok),
                "unreadable_runs": " ".join(s[:15] for s in rej),
                "deleted_runs": " ".join(dele),
                "excluded_runs": " ".join(exc),
            })
    write_csv(RESULTS / "completeness.csv", rows)

    print("| d (m) | 72 | 54 | 36 |\n|---|---|---|---|")
    for d in DISTANCES_CM:
        cells = []
        for n in CONFIGS:
            r = next(x for x in rows if x["distance_m"] == d / 100 and x["n_channels"] == n)
            c = str(r["n_usable"])
            if r["n_unreadable_present"]:
                c += f" (+{r['n_unreadable_present']} illisible)"
            if r["status"] != "complete":
                c = f"**{c} incomplet**"
            cells.append(c)
        print(f"| {d / 100:g} | " + " | ".join(cells) + " |")
    n_inc = sum(r["status"] != "complete" for r in rows)
    print(f"\n{len(rows) - n_inc}/{len(rows)} cells complete; "
          f"{sum(r['n_usable'] for r in rows)} usable runs; "
          f"{len(deleted)} deleted runs listed in the acq.py manifests; "
          f"{len(excluded)} runs in raw/autres/")
    sys.exit(0)


if __name__ == "__main__":
    main()
