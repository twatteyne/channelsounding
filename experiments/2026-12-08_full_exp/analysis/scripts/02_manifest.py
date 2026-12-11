#!/usr/bin/env python3
"""Step 1c: regenerate acquisition/raw/manifest.csv from the files that are present.

One row per file (4 per run). The original columns written by acq.py are copied from the
meta.json of the run (manifest_rows), then the script adds: full sha256, size, channel count of
the label and of the log, and the run status (`ok` or `rejected:<cause>`).
The manifest written by acq.py (152 runs, 35 of them deleted since) is kept once as
manifest_acq_original.csv. Deterministic: a second pass writes the same file.
"""
from __future__ import annotations

import shutil

from common import RAW, SUFFIXES, detected_channels, load_meta, log_day, parse_stem, \
    read_log, sha256, stems, write_csv

MANIFEST = RAW / "manifest.csv"
ORIGINAL = RAW / "manifest_acq_original.csv"
ACQ_FIELDS = ["file", "role", "distance_m", "variant", "start_time_local", "end_time_local",
              "duration_s", "n_lines", "n_pwr_lines", "n_dropped_procedures", "n_aborted_lines",
              "first_counter", "last_counter", "lpm_samples", "lpm_mean_current_a", "sha256_16",
              "note"]
FIELDS = ["run", "file", "role", "distance_m", "variant", "n_channels_label",
          "n_channels_detected", "status", "size_bytes", "sha256"] + ACQ_FIELDS[4:]
ROLES = {"_init.txt": "init", "_lpm.txt": "lpm", "_lpm.csv": "lpm_csv", "_meta.json": "meta"}


def main() -> None:
    if not ORIGINAL.exists():
        shutil.copy2(MANIFEST, ORIGINAL)
    rows = []
    for stem in stems():
        info = parse_stem(stem)
        meta = load_meta(stem)
        n = detected_channels(read_log(RAW / f"{stem}_init.txt", log_day(meta)))
        status = "ok" if n is not None else "rejected:garbled_log"
        acq = {r["file"]: r for r in meta.get("manifest_rows", [])}
        for suf in SUFFIXES:
            name = f"{stem}{suf}"
            path = RAW / name
            row = {k: "" for k in FIELDS}
            row.update({k: v for k, v in acq.get(name, {}).items() if k in FIELDS})
            row.update({
                "run": stem, "file": name, "role": ROLES[suf],
                "distance_m": info["distance_cm"] / 100, "variant": stem.split("_", 2)[2],
                "n_channels_label": info["label_n"], "n_channels_detected": n or "",
                "status": status, "size_bytes": path.stat().st_size, "sha256": sha256(path),
                "start_time_local": meta["start_wall"][:19],
                "end_time_local": meta["end_wall"][:19],
            })
            row["sha256_16"] = row["sha256"][:16]
            rows.append(row)
    write_csv(MANIFEST, rows, FIELDS)

    # checks of step 1
    runs = {r["run"] for r in rows}
    present = {p.name for p in RAW.iterdir() if p.name.endswith(SUFFIXES)}
    assert present == {r["file"] for r in rows}, "a present file is missing from the manifest"
    ok = [r for r in rows if r["role"] == "init" and r["status"] == "ok"]
    bad = [r for r in ok if str(r["n_channels_label"]) != str(r["n_channels_detected"])]
    assert not bad, f"label != log for {[r['run'] for r in bad]}"
    print(f"manifest: {len(runs)} runs, {len(rows)} files, {len(ok)} ok, "
          f"{len(runs) - len(ok)} rejected; label == log for {len(ok)}/{len(ok)} readable runs")


if __name__ == "__main__":
    main()
