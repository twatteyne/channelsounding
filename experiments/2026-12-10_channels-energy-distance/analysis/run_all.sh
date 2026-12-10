#!/usr/bin/env bash
# Regenerate results/ and ../data/manifest.csv from the raw acquisitions.
# Usage: ./run_all.sh                 (python3; override with PYTHON=..., raw folder with RAW=...)
# The raw files (1.6 GB) are not versioned: see ../README.md, section "Données".
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
RAW="${RAW:-../../2026-12-08_full_exp/acquisition/raw}"
mkdir -p results
echo "== analyse_runs"; "$PY" analyse_runs.py "$RAW" results | tee results/analyse_runs.txt
echo "== summary";      "$PY" summary.py results | tee results/summary.txt
echo "== manifest";     "$PY" manifest.py "$RAW" results ../data/manifest.csv
