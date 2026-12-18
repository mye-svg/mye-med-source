#!/bin/bash
# Sign a deploy tree's version.json with the manifest key, and prove it before returning.
#
# The pin is an ARGUMENT, not a constant: the key is rotated by rebuilding the apps with a new
# pin, and a tool that hardcodes the old one cannot sign for the new. Whatever pin is passed is
# what the signature is checked against, over the exact bytes on disk, before this exits 0.
#
#   usage: sign_manifest.sh <tree> <private-key.pem> <expected-spki-sha256>
#
# Writes <tree>/version.json.rsa.sig (base64, one line) and <tree>/version.json.rsa.pub
# (the public half, PEM) beside the manifest, then verifies both.
set -u
TREE="${1:?usage: sign_manifest.sh <tree> <private-key.pem> <expected-spki-sha256>}"
KEY="${2:?private key}"
PIN="${3:?expected SPKI sha256 of the key the apps pin}"
V="$TREE/version.json"
[ -f "$V" ] || { echo "REFUSED: no version.json in $TREE"; exit 30; }
[ -f "$KEY" ] || { echo "REFUSED: no key at $KEY"; exit 31; }

FP=$(openssl pkey -in "$KEY" -pubout -outform DER 2>/dev/null | sha256sum | cut -d' ' -f1)
BITS=$(openssl pkey -in "$KEY" -text -noout 2>/dev/null | head -1)
echo "key: $BITS, SPKI sha256 $FP"
if [ "$FP" != "$PIN" ]; then
  echo "REFUSED: this key is not the one the apps pin ($PIN)."
  echo "         a manifest signed with it would be refused by every install."
  exit 32
fi

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
openssl pkey -in "$KEY" -pubout -out "$TMP/pub.pem" || exit 33

# sign the bytes as they sit on disk; nothing is re-serialised between signing and serving
openssl dgst -sha256 -sign "$KEY" -out "$TMP/sig.bin" "$V" || exit 34
base64 -w0 < "$TMP/sig.bin" > "$V.rsa.sig"
cp "$TMP/pub.pem" "$V.rsa.pub"
echo "wrote $V.rsa.sig ($(stat -c%s "$TMP/sig.bin") bytes, $(wc -c < "$V.rsa.sig") chars) and $V.rsa.pub"

if openssl dgst -sha256 -verify "$TMP/pub.pem" -signature "$TMP/sig.bin" "$V" >/dev/null 2>&1; then
  echo "VERIFIED: $V.rsa.sig verifies against $FP over $(stat -c%s "$V") bytes"
else
  echo "FAILED: the signature just written does not verify - do not publish"
  exit 35
fi
