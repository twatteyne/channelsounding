#!/usr/bin/env python3
"""Step 4b: count valid procedures after the last MODE line and choose N.

A procedure is valid (protocol §7.2) if it has exactly N_channels I/Q lines, of distinct channels
belonging to the channel map, after the last MODE line. I/Q lines glued behind a fragment of the
`Latest distance` message are recovered (common.recover_glued_iq); any other cut line is ignored,
so a procedure that lost a tone that way is invalid.

For each usable run: number of valid procedures, longest block of consecutive valid procedures
in the file (and its counter gaps), causes of invalidity. Then N = 5 * floor(min / 5) over all
usable runs, with the constraint N >= N_MIN (plan §3). The team fixed N = N_TARGET (150) on
2026-12-11; it must be a multiple of 5, >= N_MIN. A run whose longest block of consecutive valid
procedures is shorter than N is left out of the analysis (column `kept` = 0, listed in
N_choice.txt): the rule depends on the log only, never on the estimates.
Writes analysis/results/valid_procedures.csv and analysis/results/N_choice.txt.
"""
from __future__ import annotations

from collections import Counter

from common import RAW, RESULTS, load_meta, log_day, longest_valid_run, read_csv, read_log, \
    validate, write_csv

N_MIN = 100
N_TARGET = 150          # team decision of 2026-12-11 (None: N = 5 * floor(min / 5))


def run_stats(r: dict) -> dict:
    n = int(r["n_channels_detected"])
    log = read_log(RAW / r["file"], log_day(load_meta(r["run"])))
    validate(log, n)
    after = [p for p in log.procedures if p.after_last_mode]
    start, length = longest_valid_run(log)
    block = log.procedures[start:start + length]
    gaps = sum(b.counter - a.counter - 1 for a, b in zip(block, block[1:]))
    causes = Counter()
    for p in after:
        if p.valid:
            continue
        k = len(p.channels)
        causes["missing_tones" if k < n else "extra_tones" if k > n else "bad_channels"] += 1
    return {
        "run": r["run"], "distance_m": r["distance_m"], "n_channels": n,
        "n_procedures": len(log.procedures), "n_after_mode": len(after),
        "n_valid": sum(p.valid for p in after),
        "longest_block": length,
        "longest_block_first_counter": block[0].counter if block else "",
        "longest_block_counter_gaps": gaps,
        "n_invalid_missing_tones": causes["missing_tones"],
        "n_invalid_extra_tones": causes["extra_tones"],
        "n_invalid_bad_channels": causes["bad_channels"],
        "n_recovered_iq": log.n_recovered_iq,
        "n_unparsed_lines": log.n_unparsed,
    }


def main() -> None:
    runs = [r for r in read_csv(RAW / "manifest.csv") if r["role"] == "init" and r["status"] == "ok"]
    rows = [run_stats(r) for r in runs]
    mn = min(rows, key=lambda x: x["longest_block"])
    n_max = 5 * (mn["longest_block"] // 5)
    n_choice = n_max if N_TARGET is None else N_TARGET
    assert n_choice % 5 == 0 and n_choice >= N_MIN, (n_choice, n_max)
    for x in rows:
        x["kept"] = int(x["longest_block"] >= n_choice)
    write_csv(RESULTS / "valid_procedures.csv", rows)
    below = sorted((x for x in rows if x["longest_block"] < N_MIN), key=lambda x: x["longest_block"])
    left = sorted((x for x in rows if not x["kept"]), key=lambda x: x["longest_block"])
    lines = [
        f"usable runs: {len(rows)}",
        f"min longest block of consecutive valid procedures: {mn['longest_block']} ({mn['run']})",
        f"5 * floor(min / 5) = {n_max} (upper bound)",
        f"N = {n_choice}" + (" (fixed by the team, N_TARGET)" if N_TARGET is not None else ""),
        f"constraint N >= {N_MIN}: {'OK' if n_choice >= N_MIN else 'NOT MET'}",
        f"runs with longest block < {N_MIN}: {len(below)}",
    ] + [f"  {x['run']}  block {x['longest_block']}  valid {x['n_valid']}/{x['n_after_mode']}"
         for x in below] + [
        f"runs left out (longest block < N = {n_choice}): {len(left)}",
    ] + [f"  {x['run']}  block {x['longest_block']}  valid {x['n_valid']}/{x['n_after_mode']}  "
         f"missing tones {x['n_invalid_missing_tones']}, extra {x['n_invalid_extra_tones']}, "
         f"bad channels {x['n_invalid_bad_channels']}" for x in left]
    (RESULTS / "N_choice.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
