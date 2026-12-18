#!/bin/bash
set -u
cd /tmp/src/android-app || exit 1
export JAVA_HOME=/tmp/jdk17
export PATH=$JAVA_HOME/bin:$PATH
export ANDROID_HOME=/tmp/android-sdk ANDROID_SDK_ROOT=/tmp/android-sdk
PW=$(cat /home/sandbox/.vault/mye-med-keystore-v3-password-alias-14d703/password)
ALIAS=$(printf '%s' "$PW" | cut -d: -f1); PASS=$(printf '%s' "$PW" | cut -d: -f2)
if [ "$ALIAS" = "$PASS" ]; then ALIAS=mye; fi
# fixed part of every build: the app's drama player is the site's player, so it is
# refreshed from the live site first and the build stops if the copy on disk still differs
python3 "$(dirname "$0")/sync_drama.py" || { echo "BUILD BLOCKED: drama player is out of sync with the site"; exit 3; }

if [ $# -lt 2 ]; then echo "BUILD REFUSED: pass VERSION_CODE and VERSION_NAME"; exit 4; fi
VERSION_CODE="$1"; VERSION_NAME="$2"
echo "about to sign: versionCode=$VERSION_CODE versionName=$VERSION_NAME"
VERSION_CODE="$VERSION_CODE" VERSION_NAME="$VERSION_NAME" KEYSTORE_FILE=/tmp/ks.jks \
KEYSTORE_PASSWORD="$PASS" KEY_ALIAS="$ALIAS" KEY_PASSWORD="$PASS" \
/tmp/gradle-8.7/bin/gradle --no-daemon assembleRelease

# fixed part of every build: no APK ships with a path the page asks for but does not carry
python3 $(dirname "$0")/check_assets.py --strict
ec=$?
if [ $ec -ne 0 ]; then echo "BUILD BLOCKED: asset check failed"; exit 2; fi

# fixed part of every build: the signed artefact must carry the version it was told to carry
APK=$(ls -t app/build/outputs/apk/release/*.apk 2>/dev/null | head -1)
if [ -z "$APK" ]; then echo "BUILD BLOCKED: no release apk produced"; exit 5; fi
GOT=$(/tmp/android-sdk/build-tools/34.0.0/aapt2 dump badging "$APK" 2>/dev/null | head -1 | sed -n "s/.*versionCode='\([0-9]*\)'.*/\1/p")
GOTN=$(/tmp/android-sdk/build-tools/34.0.0/aapt2 dump badging "$APK" 2>/dev/null | head -1 | sed -n "s/.*versionName='\([^']*\)'.*/\1/p")
echo "signed artefact: $APK versionCode=$GOT versionName=$GOTN"
if [ "$GOT" != "$VERSION_CODE" ] || [ "$GOTN" != "$VERSION_NAME" ]; then
  echo "BUILD BLOCKED: artefact says versionCode=$GOT versionName=$GOTN but the build was told $VERSION_CODE / $VERSION_NAME"
  exit 6
fi
