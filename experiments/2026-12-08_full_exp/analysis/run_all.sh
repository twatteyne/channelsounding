#!/usr/bin/env bash
# Rebuild everything derived from acquisition/raw/ (sessions of 2026-12-10 and 2026-12-11), in order.
# Stops at the first error. Never source the NCS toolchain in this shell.
set -euo pipefail
cd "$(dirname "$0")/scripts"
PY="${PY:-$HOME/.pyenv/versions/3.13.9/bin/python}"

./00_backup.sh                  # verify the untouched copy
"$PY" 01_relabel.py --check     # labels and meta.json must already be fixed (control only)
"$PY" 01b_exclude.py --check    # excluded runs must already be in raw/autres/ (control only)
"$PY" 02_manifest.py            # acquisition/raw/manifest.csv
"$PY" 03_completeness.py > ../results/completeness.md   # step 2
"$PY" 04_list_premode.py         # step 4a
"$PY" 05_count_valid.py          # step 4b: N
"$PY" 06_trim.py                # steps 4c-4e: acquisition/trimmed/
"$PY" 07_procedures.py           # step 5a: estimates per procedure (results/procedures.csv)
"$PY" 08_run_metrics.py          # step 5b: run/cell metrics, calibration, paired emulation
"$PY" 09_energy_profile.py       # step 5c: folded current profile, burst duration, energy fits
"$PY" 11_robustness.py          # step 5e: calibration and 5.0 m robustness, T(N) model
"$PY" 12_superres.py            # step 5f: estimators of Wieme et al. (FFT, MUSIC, MVDR), robustness only
"$PY" fig_main_error_distance.py  # main figure
"$PY" fig_s1_channel_reduction.py # secondary figure 1
"$PY" fig_s2_energy_time.py       # secondary figure 2
"$PY" fig_s3_rssi_dispersion.py   # secondary figure 3

# Separate analysis, not in the paper: measurement vs simulation of protocol v2
"$PY" 10_sim_comparison.py       # results/simulation/sim_comparison.csv, .md
"$PY" fig_sim_comparison.py      # results/simulation/fig_sim_comparison.pdf, .png
