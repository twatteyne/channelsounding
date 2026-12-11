#!/usr/bin/env bash
# Step 0: full copy of acquisition/raw/ to acquisition/raw_original_20261210/, with SHA256SUMS.
# Idempotent: if the backup exists, it is only verified (never overwritten).
set -euo pipefail
EXP="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$EXP/acquisition/raw"
DST="$EXP/acquisition/raw_original_20261210"

if [[ ! -d "$DST" ]]; then
    cp -a "$SRC" "$DST.partial"
    (cd "$DST.partial" && find . -maxdepth 1 -type f ! -name SHA256SUMS -printf '%f\n' \
        | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS)
    # the copy must match the source, file by file
    (cd "$SRC" && sha256sum --quiet -c "$DST.partial/SHA256SUMS")
    mv "$DST.partial" "$DST"
    chmod -R a-w "$DST"
    echo "backup created: $DST"
fi
(cd "$DST" && sha256sum --quiet -c SHA256SUMS)
echo "backup verified: $(wc -l < "$DST/SHA256SUMS") files OK"
