#!/bin/sh
# Run before any `wrangler pages deploy` of the site tree.
#   1. every served js file must parse
#   2. the lesson-id matchers must behave (tests/lesson-id.test.mjs), run against the TREE BEING DEPLOYED
# Usage: sh tools/deploy/predeploy-check.sh [/tmp/d_drama]
# Why: on 17 Dec an unnumbered lesson id ("U1") was silently unmatched by two features that compared
# ids with unary plus, and a sheet render error would have broken every part. A check that only
# exists in a transcript gets deleted by the next cleanup.
set -e
TREE="${1:-/tmp/d_drama}"
for f in "$TREE"/js/*.js; do
  node --check "$f" >/dev/null || { echo "SYNTAX FAIL $f"; exit 1; }
done
node "$(dirname "$0")/../../tests/lesson-id.test.mjs" "$TREE/js/app.js"
echo "predeploy checks OK for $TREE"
