#!/bin/bash
# Sign version.json so the app accepts it, and prove the signature against the pinned key.
#
# The app verifies version.json.rsa.sig with an RSA-3072 key compiled into it
# (ContentUpdater.MANIFEST_PUBKEY_B64, SPKI sha256 27df86af...6159). A signature from any other
# key is refused, so this checks the key's own fingerprint before it signs anything: a manifest
# signed with the wrong key looks signed and is rejected by every install.
#
#   usage: sign_manifest.sh <tree> <private key pem>
set -u
TREE="${1:?usage: sign_manifest.sh <tree> <private key pem>}"
KEY="${2:?private key pem}"
PIN=27df86af73ebd9a0ac1f674814212d07773d9668e6d419b9fab59154c80d6159
V="$TREE/version.json"
[ -f "$V" ] || { echo "REFUSED: no version.json in $TREE"; exit 30; }
[ -f "$KEY" ] || { echo "REFUSED: no key at $KEY"; exit 31; }

FP=$(openssl pkey -in "$KEY" -pubout -outform DER 2>/dev/null | sha256sum | cut -d' ' -f1)
BITS=$(openssl pkey -in "$KEY" -text -noout 2>/dev/null | head -1)
echo "key: $BITS, SPKI sha256 $FP"
if [ "$FP" != "$PIN" ]; then
  echo "REFUSED: this key is not the one the app trusts (pin $PIN)."
  echo "         a manifest signed with it would be rejected by every install."
  exit 32
fi

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
openssl pkey -in "$KEY" -pubout -outform DER -out "$TMP/pub.der" || exit 33
openssl pkey -pubin -inform DER -in "$TMP/pub.der" -out "$TMP/pub.pem" || exit 33

# the exact bytes on disk, signed in place, never re-serialised
openssl dgst -sha256 -sign "$KEY" -out "$TMP/sig.bin" "$V" || exit 34
base64 -w0 < "$TMP/sig.bin" > "$V.rsa.sig"
echo "wrote $V.rsa.sig ($(stat -c%s "$TMP/sig.bin") bytes, $(wc -c < "$V.rsa.sig") chars)"

if openssl dgst -sha256 -verify "$TMP/pub.pem" -signature "$TMP/sig.bin" "$V" >/dev/null 2>&1; then
  echo "VERIFIED: $V.rsa.sig verifies against the pinned key over $(stat -c%s "$V") bytes"
else
  echo "FAILED: the signature just written does not verify - do not publish"
  exit 35
fi
