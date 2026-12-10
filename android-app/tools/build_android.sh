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

VERSION_CODE="${1:-77}" VERSION_NAME="${2:-9.0.58}" KEYSTORE_FILE=/tmp/ks.jks \
KEYSTORE_PASSWORD="$PASS" KEY_ALIAS="$ALIAS" KEY_PASSWORD="$PASS" \
/tmp/gradle-8.7/bin/gradle --no-daemon assembleRelease

# fixed part of every build: no APK ships with a path the page asks for but does not carry
python3 $(dirname "$0")/check_assets.py --strict
ec=$?
if [ $ec -ne 0 ]; then echo "BUILD BLOCKED: asset check failed"; exit 2; fi
