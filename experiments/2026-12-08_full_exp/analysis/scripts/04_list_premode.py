#!/usr/bin/env python3
"""Step 4a: list the procedures recorded before the last MODE line (channel switch by button).

30 runs (08:40 -> 11:13) start with `CS procedures disabled`, a MODE line and the new CS config;
the procedures logged before the last MODE line still use the previous channel map. They are
excluded from the trimmed data. Writes analysis/results/premode_procedures.csv.
"""
from __future__ import annotations

from common import RAW, RESULTS, load_meta, log_day, read_csv, read_log, write_csv


def main() -> None:
    runs = [r for r in read_csv(RAW / "manifest.csv") if r["role"] == "init" and r["status"] == "ok"]
    rows, n_runs = [], 0
    for r in runs:
        stem = r["run"]
        log = read_log(RAW / r["file"], log_day(load_meta(stem)))
        if not log.mode_lines:
            continue
        n_runs += 1
        last_mode_line, n_mode = log.mode_lines[-1]
        for p in log.procedures:
            if p.after_last_mode:
                continue
            rows.append({"run": stem, "n_channels_run": r["n_channels_detected"],
                         "mode_n_channels": n_mode, "n_mode_lines": len(log.mode_lines),
                         "counter": p.counter, "n_tones": len(p.channels),
                         "first_time": p.first_time.time().isoformat(timespec="milliseconds"),
                         "pwr_time": p.pwr_time.time().isoformat(timespec="milliseconds"),
                         "mode_time": log.times[last_mode_line].time().isoformat(
                             timespec="milliseconds")})
    write_csv(RESULTS / "premode_procedures.csv", rows,
              ["run", "n_channels_run", "mode_n_channels", "n_mode_lines", "counter", "n_tones",
               "first_time", "pwr_time", "mode_time"])
    per_run = {}
    for x in rows:
        per_run[x["run"]] = per_run.get(x["run"], 0) + 1
    print(f"{n_runs} runs with a MODE line; {len(rows)} procedures before the last MODE line "
          f"(max {max(per_run.values(), default=0)} per run)")


if __name__ == "__main__":
    main()
