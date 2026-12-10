"""Write data/manifest.csv: one line per raw file of the 2026-12-10 runs, with size and sha256,
joined with the per-run verdict of results/runs.csv.

Usage: python manifest.py <raw_dir> <results_dir> <manifest.csv>
"""
import csv, hashlib, re, sys
from pathlib import Path

RAW, RES, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
NAME = re.compile(r"^(\d{8}-\d{6})_d(\d{4})cm_(c\d+_tx-?\d+_s\d+)_(init\.txt|lpm\.csv|lpm\.txt|meta\.json)$")
runs = {r["stem"]: r for r in csv.DictReader(open(RES / "runs.csv"))}
rows = []
for p in sorted(RAW.glob("20261210-*")):
    m = NAME.match(p.name)
    if not m: continue
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    stem = p.name[:-len(m.group(4)) - 1]; r = runs.get(stem, {})
    rows.append(dict(file=p.name, run=stem, distance_m=int(m.group(2)) / 100, label=m.group(3),
                     real_channels=r.get("real_ch", ""), n_valid_procedures=r.get("n_valid", ""),
                     verdict=r.get("verdict", ""), size_bytes=p.stat().st_size, sha256=h.hexdigest()))
OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(f"{len(rows)} files -> {OUT}")
