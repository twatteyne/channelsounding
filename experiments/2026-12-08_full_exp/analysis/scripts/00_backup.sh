#!/usr/bin/env bash
# Step 0: read-only copy of the raw files of each session day, with SHA256SUMS.
#   raw_original_20261210/  full copy of acquisition/raw/ as found on 2026-12-11 morning
#   raw_original_20261211/  files of the 2026-12-11 session (raw/ and raw/autres/), before any
#                           rename, + the acquisition manifest rows of that day
# Idempotent: an existing backup is only verified (never overwritten).
set -euo pipefail
EXP="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$EXP/acquisition/raw"

finish() {   # $1 = partial dir, $2 = final dir
    (cd "$1" && find . -maxdepth 1 -type f ! -name SHA256SUMS -printf '%f\n' \
        | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS)
    mv "$1" "$2"
    chmod -R a-w "$2"
    echo "backup created: $2"
}

# session of 2026-12-10: full copy of raw/
DST="$EXP/acquisition/raw_original_20261210"
if [[ ! -d "$DST" ]]; then
    cp -a "$SRC" "$DST.partial"
    diff -rq "$SRC" "$DST.partial" > /dev/null      # the copy must match the source
    finish "$DST.partial" "$DST"
fi

# session of 2026-12-11: its own files only
DST="$EXP/acquisition/raw_original_20261211"
if [[ ! -d "$DST" ]]; then
    mkdir "$DST.partial"
    cp -a "$SRC"/20261211-* "$DST.partial"/
    if compgen -G "$SRC/autres/20261211-*" > /dev/null; then
        cp -a "$SRC"/autres/20261211-* "$DST.partial"/
    fi
    cp -a "$SRC/manifest_acq_20261211.csv" "$DST.partial"/
    for f in "$DST.partial"/*; do                    # the copy must match the source
        b="$(basename "$f")"
        if [[ -e "$SRC/$b" ]]; then cmp -s "$f" "$SRC/$b"; else cmp -s "$f" "$SRC/autres/$b"; fi
    done
    finish "$DST.partial" "$DST"
fi

for d in "$EXP"/acquisition/raw_original_*/; do
    (cd "$d" && sha256sum --quiet -c SHA256SUMS)
    echo "backup verified: $(basename "$d"), $(wc -l < "$d/SHA256SUMS") files OK"
done
