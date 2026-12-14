#!/bin/bash
# Preview deploy for gating. Prints the preview URL. Does not touch production.
set -u
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
# The repo's shell goes onto the mirror before anything is built from it: a preview that carries
# the live shell while the repo holds a different one is the exact failure this pipeline exists to
# prevent.
bash "$(dirname "$0")/overlay_shell.sh" "$MIRROR" || { echo "PREVIEW REFUSED: shell overlay failed"; exit 2; }
WR=/home/sandbox/.npm/_npx/c943b712072b77c4/node_modules/.bin/wrangler
cd "$MIRROR" || exit 1
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
"$WR" pages deploy . --project-name=mye-med --branch gate --commit-dirty=true 2>&1 | grep -oE 'https://[a-z0-9]+\.mye-med\.pages\.dev' | head -1
