#!/usr/bin/env python3
"""Step 1a: give each run the channel label it was really recorded with.

The label `c<N>` of a file name was typed by hand. The real number of channels is read in the log
(tones per procedure after the last MODE line, common.detected_channels). When they differ, the
4 files of the run are renamed and their meta.json (stem, variant, manifest_rows[].file/variant)
is updated. Step 1b: every meta.json is then aligned with its file name. Every operation is appended to acquisition/raw/relabel_log.csv.

Only identities change: the content of _init.txt, _lpm.txt and _lpm.csv is never touched.
Idempotent: a second pass finds nothing to do. `--check` only reports (non-zero exit if work left).
"""
from __future__ import annotations

import argparse
import json
import sys

from common import RAW, SUFFIXES, load_meta, log_day, parse_stem, read_csv, read_log, \
    detected_channels, sha256, stems, write_csv

LOG = RAW / "relabel_log.csv"
FIELDS = ["old_name", "new_name", "reason", "sha256_before", "sha256_after"]


def meta_fix(meta: dict, stem: str) -> bool:
    """Align stem, variant and manifest_rows of a meta.json with the file stem. True if changed."""
    variant = stem.split("_", 2)[2]          # c72_tx0_s1
    changed = False
    if meta.get("stem") != stem:
        meta["stem"], changed = stem, True
    if meta.get("variant") != variant:
        meta["variant"], changed = variant, True
    for row in meta.get("manifest_rows", []):
        role = row["file"].rsplit("_", 1)[1]                    # init.txt / lpm.txt
        name = f"{stem}_{role}"
        if row["file"] != name:
            row["file"], changed = name, True
        if row.get("variant") != variant:
            row["variant"], changed = variant, True
    return changed


def write_meta(path, meta) -> None:
    path.chmod(0o644)
    path.write_text(json.dumps(meta, indent=2) + "\n")


def relabel(check: bool) -> list[dict]:
    ops = []
    for stem in stems():
        info = parse_stem(stem)
        meta = load_meta(stem)
        n = detected_channels(read_log(RAW / f"{stem}_init.txt", log_day(meta)))
        if n is None or n == info["label_n"]:
            continue
        new = stem.replace(f"_c{info['label_n']}_", f"_c{n}_", 1)
        reason = f"log has {n} tones per procedure, label said c{info['label_n']}"
        for suf in SUFFIXES:
            src, dst = RAW / f"{stem}{suf}", RAW / f"{new}{suf}"
            if dst.exists():
                sys.exit(f"refusing to overwrite {dst.name}")
            before = sha256(src)
            if not check:
                src.rename(dst)
                if suf == "_meta.json":
                    m = load_meta(new)
                    meta_fix(m, new)
                    write_meta(dst, m)
            ops.append({"old_name": src.name, "new_name": dst.name, "reason": reason,
                        "sha256_before": before,
                        "sha256_after": "" if check else sha256(dst)})
    return ops


def align_metas(check: bool) -> list[dict]:
    """Step 1b: a run renamed by hand after acquisition (102231: c54 -> c36) kept the old
    stem/variant in its meta.json. Align every meta.json with its file name."""
    ops = []
    for stem in stems():
        path = RAW / f"{stem}_meta.json"
        meta = load_meta(stem)
        old_variant = meta.get("variant")
        if not meta_fix(meta, stem):
            continue
        before = sha256(path)
        if not check:
            write_meta(path, meta)
        ops.append({"old_name": path.name, "new_name": path.name,
                    "reason": f"meta.json said {old_variant}, aligned with file name",
                    "sha256_before": before, "sha256_after": "" if check else sha256(path)})
    return ops


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="report only, change nothing")
    args = ap.parse_args()
    ops = relabel(args.check)
    ops += align_metas(args.check)
    for op in ops:
        print(f"{'TODO' if args.check else 'done'}: {op['old_name']} -> {op['new_name']}")
    if ops and not args.check:
        old = read_csv(LOG) if LOG.exists() else []
        write_csv(LOG, old + ops, FIELDS)
    print(f"{len(ops)} file operation(s){' pending' if args.check else ''}")
    sys.exit(1 if args.check and ops else 0)


if __name__ == "__main__":
    main()
