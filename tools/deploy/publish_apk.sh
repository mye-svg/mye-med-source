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

[ -n "${GH_TOKEN:-}" ] || { echo "REFUSED: GH_TOKEN is not set"; exit 26; }

if curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $GH_TOKEN" \
     "https://api.github.com/repos/$REPO/releases/tags/$TAG" | grep -q '^200$'; then
  echo "REFUSED: release $TAG already exists in $REPO - publishing would not be reversible"
  echo "         for phones that already fetched the old asset under this tag."
  exit 23
fi

# The asset NAME is what /apk resolves; a release label is not a name. gh release create
# <file>#<label> sets the label and keeps the file's own name, so an APK uploaded that way
# lands as app-release.apk and the route 404s - which is exactly what the smoke test below
# caught on the first attempt. The asset is uploaded through the API with the name spelled out.
RID=$(curl -sS -X POST -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
  --data "$(jq -n --arg t "$TAG" --arg n "MYE MED Android $V" --arg b "Android $V. APK served at https://mye-med.pages.dev/apk/$NAME" \
     '{tag_name:$t,name:$n,body:$b,draft:false,prerelease:false}')" \
  "https://api.github.com/repos/$REPO/releases" | jq -r '.id // empty')
[ -n "$RID" ] || { echo "REFUSED: the release could not be created"; exit 24; }

UP=$(curl -sS -X POST -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
  -H "Content-Type: application/vnd.android.package-archive" --data-binary @"$APK" \
  "https://uploads.github.com/repos/$REPO/releases/$RID/assets?name=$NAME")
GOT_NAME=$(printf '%s' "$UP" | jq -r '.name // empty')
GOT_SHA=$(printf '%s' "$UP" | jq -r '.digest // empty' | sed 's/^sha256://')
GOT_SIZE=$(printf '%s' "$UP" | jq -r '.size // empty')
if [ "$GOT_NAME" != "$NAME" ] || [ "$GOT_SHA" != "$WANT" ] || [ "$GOT_SIZE" != "$BYTES" ]; then
  echo "REFUSED: the uploaded asset is not the file that was checked"
  echo "         name=$GOT_NAME (want $NAME) sha=$GOT_SHA (want $WANT) size=$GOT_SIZE (want $BYTES)"
  echo "         the release $TAG is left in place so it can be deleted deliberately:"
  echo "         gh release delete $TAG --repo $REPO --yes --cleanup-tag"
  exit 27
fi
echo "asset $GOT_NAME uploaded: $GOT_SIZE bytes, sha256 $GOT_SHA"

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
