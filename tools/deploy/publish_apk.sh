#!/bin/bash
# Publish ONE built APK so the site can serve it at /apk/<name>.apk.
#
# /apk is a Pages Function (site/functions/apk/[[path]].js) that proxies to a release asset in
# mye-svg/mye-med: it reads the version out of the file name, looks up tag v<version>, and streams
# that asset. So "publishing the APK" is exactly: a NON-DRAFT release v<version> holding an asset
# named mye-med-android-<version>.apk. A draft is invisible to the function, which is why a draft
# release looks published in the repo and 404s for every phone.
#
# This does not touch version.json: the manifest and its .rsa.sig are signed where the key lives,
# and no phone moves until version.json names the new build.
#
#   usage: publish_apk.sh <versionName> <apk path> <expected sha256> --yes
set -u
V="${1:?usage: publish_apk.sh <versionName> <apk> <sha256> --yes}"
APK="${2:?apk path}"
WANT="${3:?expected sha256}"
CONFIRM="${4:-}"
REPO=mye-svg/mye-med
NAME="mye-med-android-$V.apk"
TAG="v$V"

[ "$CONFIRM" = "--yes" ] || { echo "REFUSED: this publishes to every phone that checks for updates. Re-run with --yes."; exit 20; }
[ -f "$APK" ] || { echo "REFUSED: no such APK: $APK"; exit 21; }

GOT=$(sha256sum "$APK" | cut -d' ' -f1)
if [ "$GOT" != "$WANT" ]; then
  echo "REFUSED: sha256 of $APK is $GOT, expected $WANT"
  echo "         the file being published is not the file that was checked."
  exit 22
fi
BYTES=$(stat -c%s "$APK")
MD5=$(md5sum "$APK" | cut -d' ' -f1)

if gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1; then
  echo "REFUSED: release $TAG already exists in $REPO - publishing would not be reversible"
  echo "         for phones that already fetched the old asset under this tag."
  exit 23
fi

gh release create "$TAG" "$APK#$NAME" --repo "$REPO" \
  --title "MYE MED Android $V" \
  --notes "Android $V. APK served at https://mye-med.pages.dev/apk/$NAME" \
  || exit 24

# prove the route answers before anyone is told it is live
code=$(curl -s -o /dev/null -w '%{http_code}' -r 0-1023 "https://mye-med.pages.dev/apk/$NAME")
echo "route /apk/$NAME -> HTTP $code"
[ "$code" = "200" ] || [ "$code" = "206" ] || { echo "ROUTE NOT SERVING - do not announce"; exit 25; }

cat <<EOF

APK published. Now the manifest, which is what actually moves phones:
  version.json  version=$V  androidver=$V  versionName=$V  versionCode=<the code in this APK>
                apk=https://mye-med.pages.dev/apk/$NAME
                apkSha256=$GOT
                size=$BYTES
                md5=$MD5
  then regenerate version.json.rsa.sig over the new bytes (RSA-3072, 384 bytes, pinned key)
  then deploy the tree: tools/deploy/pages_deploy.sh <tree> mye-med
EOF
