#!/bin/bash
# Fingerprint of the deploy content, defined once.
#
# publish.sh refuses to deploy unless a gate verdict carries a PASS for exactly this content, and
# gate_run.sh stamps that verdict with this value. The two must use the same recipe or the guard
# compares two different things: publish.sh called a helper of this name that was never in the repo,
# so its side of the comparison was an empty string.
#
# The recipe is copied from gate_run.sh on purpose. If it changes, change both.
#
#   usage: fpr.sh [tree]     (default: the current directory)
set -u
cd "${1:-.}" || exit 1
{ cat version.json sw.js index.html practical/data.json; cat practical/d/*.json; } 2>/dev/null | md5sum | cut -d' ' -f1
