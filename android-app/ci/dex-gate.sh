#!/usr/bin/env bash
# The release dex gate.
#
# Two things must be true of the APK that ships, and both are read out of the dex, not out of the
# source: the manifest-signature code is in it, and the test hook is not. A source review cannot
# show either, because minifyEnabled is false and a guarded string still lands in the constant pool.
#
# usage: dex-gate.sh path/to/app-release.apk
set -uo pipefail

APK=${1:-}
if [ -z "$APK" ] || [ ! -f "$APK" ]; then
  echo "dex-gate: give me the built APK (usage: dex-gate.sh app-release.apk)" >&2
  exit 2
fi

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

unzip -q -o "$APK" 'classes*.dex' -d "$WORK" || { echo "dex-gate: no classes*.dex in $APK" >&2; exit 2; }
shopt -s nullglob
DEXES=("$WORK"/classes*.dex)
[ "${#DEXES[@]}" -gt 0 ] || { echo "dex-gate: no dex files extracted" >&2; exit 2; }

echo "dex-gate: $APK, ${#DEXES[@]} dex file(s), $(stat -c %s "$APK") bytes"

fail=0
count() { # count a fixed string across every dex
  local needle=$1 total=0 n
  for d in "${DEXES[@]}"; do
    n=$(grep -a -c -F -- "$needle" "$d" 2>/dev/null || true)
    total=$((total + ${n:-0}))
  done
  echo "$total"
}

echo "-- the test hook must be absent (0 everywhere)"
for forbidden in mye_test manifest_url manifest_sig_url fail_rename; do
  n=$(count "$forbidden")
  printf '   %-18s %s\n' "$forbidden" "$n"
  if [ "$n" != "0" ]; then
    echo "   FAIL the release dex carries $forbidden" >&2
    fail=1
  fi
done

echo "-- the signature path must be present (above 0)"
for required in 'version.json.rsa.sig' 'SHA256withRSA'; do
  n=$(count "$required")
  printf '   %-18s %s\n' "$required" "$n"
  if [ "$n" = "0" ]; then
    echo "   FAIL the release dex does not carry $required" >&2
    fail=1
  fi
done

if [ "$fail" = 0 ]; then
  echo "dex-gate: PASSED"
else
  echo "dex-gate: FAILED" >&2
fi
exit "$fail"
