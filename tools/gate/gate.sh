#!/usr/bin/env bash
# MYE_N pre-publish gate. Run BEFORE every deploy.
#   bash tools/gate/gate.sh [base_url]
# Exit 0 = safe to publish. Exit 1 = blocked: do not deploy.
set -u
BASE="${1:-https://mye-med.pages.dev}"
HERE="$(cd "$(dirname "$0")" && pwd)"
rc=0
python3 "$HERE/gate.py" "$BASE" || rc=1
node "$HERE/gate_browser.mjs" "$BASE" /tmp/gate-mobile.png || rc=1
echo
if [ "$rc" -ne 0 ]; then
  echo "GATE: BLOCKED — do not publish. Fix the FAIL lines above."
else
  echo "GATE: OK — safe to publish."
fi
exit "$rc"
