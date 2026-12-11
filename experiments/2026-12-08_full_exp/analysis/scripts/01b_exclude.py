#!/usr/bin/env python3
"""Step 1d: move the runs left out of the analysis to acquisition/raw/autres/, with the reason.

Nothing is deleted: the 4 files of a run are moved (renaming is allowed, content is untouched) and
every run in autres/ gets one line in acquisition/raw/exclusion_log.csv. The read-only backups
raw_original_20261210/ and raw_original_20261211/ keep every file.

Rules (decisions of the team, 2026-12-11, unless stated otherwise):
- runs of 2026-12-10 at 5.0 and 5.2 m: replaced by the session of 2026-12-11 (4.9 to 5.2 m);
- runs of 2026-12-11 at 5.2 m with 36 channels, 17:45-17:48: moved to autres/ by the team after an
  incident during the recording (details to document in the session form);
- 20261211-163923: test run of 4.6 s (44 procedures, fewer than the 150 kept per run), file name
  says 20 m but cs_de estimates about 6 m (analysis rule: a run must hold N procedures);
- every other run at 4.8, 4.9, 5.1 and 5.2 m: distances removed from the analysis (team decision,
  2026-12-12); 5.0 m (session of 2026-12-11) is the only distance kept around 5 m.
Idempotent: a second pass moves nothing and rewrites the same log. `--check` only reports.
"""
from __future__ import annotations

import argparse
import sys

from common import RAW, SUFFIXES, parse_stem, sha256, stems, write_csv

OUT = RAW / "autres"
LOG = RAW / "exclusion_log.csv"
FIELDS = ["run", "distance_m", "n_channels", "reason", "sha256_init"]

REPLACED = "replaced by the session of 2026-12-11 (team decision, 2026-12-11)"
INCIDENT = "incident during the recording, run set aside by the team (2026-12-11); details to document"
SCOPE = "distance removed from the analysis, only 5.0 m kept around 5 m (team decision, 2026-12-12)"
TEST = "test run of 4.6 s (44 procedures < 150 kept per run); estimates ~6 m, not 20 m"


def reason_for(stem: str) -> str | None:
    info = parse_stem(stem)
    day, t = stem[:8], stem[9:15]
    if day == "20261210" and info["distance_cm"] in (500, 520):
        return REPLACED
    if day == "20261211" and info["distance_cm"] == 520 and info["label_n"] == 36 \
            and "174500" <= t <= "174900":
        return INCIDENT
    if stem[:15] == "20261211-163923":
        return TEST
    if info["distance_cm"] in (480, 490, 510, 520):
        return SCOPE
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="report only, move nothing")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    todo = [s for s in stems() if reason_for(s)]
    for stem in todo:
        for suf in SUFFIXES:
            src, dst = RAW / f"{stem}{suf}", OUT / f"{stem}{suf}"
            if dst.exists():
                sys.exit(f"refusing to overwrite {dst}")
            if not args.check:
                src.rename(dst)
        print(f"{'TODO' if args.check else 'moved'}: {stem} ({reason_for(stem)})")
    if args.check:
        print(f"{len(todo)} run(s) to move")
        sys.exit(1 if todo else 0)
    rows = []
    for stem in stems(OUT):
        reason = reason_for(stem)
        if reason is None:
            sys.exit(f"{stem} is in autres/ without a rule: add its reason to {__file__}")
        info = parse_stem(stem)
        rows.append({"run": stem, "distance_m": info["distance_cm"] / 100,
                     "n_channels": info["label_n"], "reason": reason,
                     "sha256_init": sha256(OUT / f"{stem}_init.txt")})
    write_csv(LOG, rows, FIELDS)
    print(f"{len(todo)} run(s) moved; {len(rows)} run(s) in autres/ (exclusion_log.csv)")


if __name__ == "__main__":
    main()
