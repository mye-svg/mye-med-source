#!/bin/bash
cd /tmp
for spec in "$@"; do
  IFS=, read -r c p h <<< "$spec"
  python3 pharm_add.py pharm "$c" "$p" "/tmp/$h" 2>&1 | tail -1
  ./gen_publish.sh pharm "$c" "$p" 2>&1 | tail -3 | head -1
done
