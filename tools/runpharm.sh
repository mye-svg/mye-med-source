#!/bin/bash
W="${MYE_WORK:-${TMPDIR:-/tmp}/mye}"; export MYE_WORK="$W"
cd "$W"
for spec in "$@"; do
  IFS=, read -r c p h <<< "$spec"
  python3 pharm_add.py pharm "$c" "$p" "$W/$h" 2>&1 | tail -1
  ./gen_publish.sh pharm "$c" "$p" 2>&1 | tail -3 | head -1
done
