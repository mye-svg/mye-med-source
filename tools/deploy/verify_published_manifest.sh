#!/bin/bash
# The deploy's own gate: fetch what the site is actually serving and verify it.
#
# A pipeline that cannot check its own signature is how a manifest came to be served with a
# signature that did not verify - twice in three days. Run this AFTER a deploy and before
# anyone is told the update is live. It reads the published bytes, not the tree.
#
#   usage: verify_published_manifest.sh <expected-spki-sha256> [base-url]
set -u
PIN="${1:?expected SPKI sha256 of the key the apps pin}"
BASE="${2:-https://mye-med.pages.dev}"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

for f in version.json version.json.rsa.sig version.json.rsa.pub; do
  code=$(curl -s -o "$TMP/$f" -w '%{http_code}' --max-time 30 "$BASE/$f")
  [ "$code" = "200" ] || { echo "FAILED: $BASE/$f -> HTTP $code"; exit 40; }
  [ -s "$TMP/$f" ] || { echo "FAILED: $BASE/$f is empty"; exit 41; }
done

FP=$(openssl pkey -pubin -in "$TMP/version.json.rsa.pub" -outform DER 2>/dev/null | sha256sum | cut -d' ' -f1)
if [ "$FP" != "$PIN" ]; then
  echo "FAILED: the published public key is $FP, the apps pin $PIN"; exit 42
fi
base64 -d < "$TMP/version.json.rsa.sig" > "$TMP/sig.bin" 2>/dev/null || { echo "FAILED: signature is not base64"; exit 43; }
if openssl dgst -sha256 -verify "$TMP/version.json.rsa.pub" -signature "$TMP/sig.bin" "$TMP/version.json" >/dev/null 2>&1; then
  echo "VERIFIED: $BASE/version.json ($(stat -c%s "$TMP/version.json") bytes) against $FP"
  echo "version $(jq -r '.versionName // .version' "$TMP/version.json") code $(jq -r '.versionCode' "$TMP/version.json") apk $(jq -r '.apk' "$TMP/version.json")"
else
  echo "FAILED: the signature the site serves does not verify over the bytes it serves"; exit 44
fi
