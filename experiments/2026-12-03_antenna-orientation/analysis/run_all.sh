#!/usr/bin/env bash
# Regenerate every figure and table of results/ from ../data/raw.
# Usage: ./run_all.sh            (uses "python3", override with PYTHON=...)
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
mkdir -p results
for script in plot_rssi_distance plot_distance_estimate rssi_to_distance compare_methods; do
	echo "== $script"
	"$PY" "$script.py" | sed "s|$PWD/||" | tee "results/$script.txt"
done
