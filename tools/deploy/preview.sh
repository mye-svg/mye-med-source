#!/bin/bash
# Preview deploy for gating. Prints the preview URL. Does not touch production.
set -u
MIRROR="${MYE_MIRROR:-/tmp/prodD}"
WR=/home/sandbox/.npm/_npx/c943b712072b77c4/node_modules/.bin/wrangler
cd "$MIRROR" || exit 1
export CLOUDFLARE_API_TOKEN=$(cat /home/sandbox/.vault/cloudflare-api-token-677521/password)
"$WR" pages deploy . --project-name=mye-med --branch gate --commit-dirty=true 2>&1 | grep -oE 'https://[a-z0-9]+\.mye-med\.pages\.dev' | head -1
