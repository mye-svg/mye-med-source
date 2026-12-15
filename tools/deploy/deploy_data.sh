#!/usr/bin/env bash
# A site-only data deploy (the Sakina daily merge, a catalogue refresh, any tree with no
# lesson in it). The class lives here, in the routine, not in whoever is running it: a
# data merge cannot be refused for a gate it was never subject to, and it cannot quietly
# borrow the lesson path either.
set -euo pipefail
export MYE_DEPLOY_CLASS=data
exec bash "$(dirname "$0")/pages_deploy.sh" "$@"
