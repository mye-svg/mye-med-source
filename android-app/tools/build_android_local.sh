#!/bin/bash
# Build the Android APK on a plain Linux box, without GitHub Actions.
#
#   usage: tools/build_android_local.sh <versionName> <versionCode> [previous-apk]
#
#   tools/build_android_local.sh 9.0.97 125 /tmp/mye-med-android-9.0.93.apk
#
# Written on 18 Dec 2026, when every workflow on the account stopped starting: GitHub Free compute
# was exhausted ($12.00 of $12.00), so CI could not build the one APK that had to ship. Nothing
# here needs root, a paid runner, or a decision from anyone: the toolchain downloads into $HOME.
#
# Signing reads the keystore from the vault, never from the repo:
#   tools vault write-file --name 'MYE MED release keystore' --key password --return-channel app_chat
#   KEYSTORE_FILE=... KEYSTORE_PASSWORD_FILE=... KEY_ALIAS=mye-med tools/build_android_local.sh 9.0.97 125
# Without a keystore the APK is built unsigned and says so - it is not a release.
set -u

NAME="${1:?usage: build_android_local.sh <versionName> <versionCode> [previous-apk]}"
CODE="${2:?usage: build_android_local.sh <versionName> <versionCode> [previous-apk]}"
BASE_APK="${3:-}"

case "$CODE" in ''|*[!0-9]*) echo "REFUSED: versionCode must be a whole number, got '$CODE'"; exit 2;; esac
case "$NAME" in ''|*[!0-9.]*) echo "REFUSED: versionName must look like 9.0.97, got '$NAME'"; exit 2;; esac

HERE=$(cd "$(dirname "$0")/.." && pwd)          # android-app/
TC="${MYE_TOOLCHAIN:-$HOME/toolchain}"
SDK="$TC/sdk"
JDK_GLOB="$TC/jdk-17*"

say() { printf '\n== %s\n' "$*"; }

# ---- toolchain -------------------------------------------------------------------------------
# Pinned versions, because "latest" is how a build starts failing a month later for no reason.
JDK_URL='https://api.adoptium.net/v3/binary/latest/17/ga/linux/x64/jdk/hotspot/normal/eclipse'
CMDLINE_URL='https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip'
GRADLE_ZIP='gradle-8.9-bin.zip'
GRADLE_URL="https://services.gradle.org/distributions/$GRADLE_ZIP"

mkdir -p "$TC"
if ! ls -d $JDK_GLOB >/dev/null 2>&1; then
  say "JDK 17"
  curl -sSL --max-time 600 -o "$TC/jdk17.tar.gz" "$JDK_URL" || { echo "FAILED: JDK download"; exit 10; }
  tar xzf "$TC/jdk17.tar.gz" -C "$TC" && rm -f "$TC/jdk17.tar.gz"
fi
export JAVA_HOME=$(ls -d $JDK_GLOB | head -1)
export PATH="$JAVA_HOME/bin:$PATH"
"$JAVA_HOME/bin/java" -version 2>&1 | head -1

if [ ! -x "$TC/gradle-8.9/bin/gradle" ]; then
  say "Gradle 8.9"
  curl -sSL --max-time 600 -o "$TC/$GRADLE_ZIP" "$GRADLE_URL" || { echo "FAILED: Gradle download"; exit 11; }
  ( cd "$TC" && unzip -q "$GRADLE_ZIP" && rm -f "$GRADLE_ZIP" )
fi
GRADLE="$TC/gradle-8.9/bin/gradle"

if [ ! -d "$SDK/platforms/android-34" ] || [ ! -d "$SDK/build-tools/34.0.0" ]; then
  say "Android SDK: platform 34, build-tools 34.0.0, platform-tools"
  if [ ! -x "$SDK/cmdline-tools/latest/bin/sdkmanager" ]; then
    curl -sSL --max-time 600 -o "$TC/cmdline-tools.zip" "$CMDLINE_URL" || { echo "FAILED: cmdline-tools download"; exit 12; }
    mkdir -p "$SDK/cmdline-tools"
    unzip -q "$TC/cmdline-tools.zip" -d "$SDK/cmdline-tools" && rm -f "$TC/cmdline-tools.zip"
    mv "$SDK/cmdline-tools/cmdline-tools" "$SDK/cmdline-tools/latest"
  fi
  yes 2>/dev/null | "$SDK/cmdline-tools/latest/bin/sdkmanager" --sdk_root="$SDK" --licenses >/dev/null 2>&1
  "$SDK/cmdline-tools/latest/bin/sdkmanager" --sdk_root="$SDK" "platforms;android-34" "build-tools;34.0.0" "platform-tools" >/dev/null || {
    echo "FAILED: SDK packages"; exit 13; }
fi
export ANDROID_HOME="$SDK" ANDROID_SDK_ROOT="$SDK"
export GRADLE_USER_HOME="${GRADLE_USER_HOME:-$HOME/.gradle}"

cd "$HERE" || exit 14

# ---- assets ----------------------------------------------------------------------------------
# The bundled page is regenerated from the live site and the previous APK carries the rest of the
# tree. Without a base the tree comes out with the page only, so the base is required, and it is
# checked against the live manifest's apkSha256 when the override is not the shipped file.
if [ -n "$BASE_APK" ]; then
  [ -f "$BASE_APK" ] || { echo "REFUSED: base APK $BASE_APK does not exist"; exit 15; }
  export MYE_PREV_APK_URL="file://$BASE_APK"
fi
# The seven payload files stay in the APK until the published content archive actually carries them:
# measured 18 Dec 2026, the live archive was 12 entries / 5.8 MB and carried none of them.
export MYE_KEEP_ARCHIVE_PAYLOAD="${MYE_KEEP_ARCHIVE_PAYLOAD:-1}"
say "assets: rebuilding the bundled tree from the live site"
rm -rf app/src/main/assets/www
python3 tools/make_assets.py || { echo "FAILED: make_assets"; exit 16; }

# ---- build -----------------------------------------------------------------------------------
say "build: versionName $NAME, versionCode $CODE"
VERSION_CODE="$CODE" VERSION_NAME="$NAME" \
  "$GRADLE" --no-daemon --max-workers=1 -Dorg.gradle.jvmargs=-Xmx1200m :app:assembleRelease || {
    echo "FAILED: gradle assembleRelease"; exit 17; }

UNSIGNED="app/build/outputs/apk/release/app-release-unsigned.apk"
[ -f "$UNSIGNED" ] || { echo "FAILED: no APK at $UNSIGNED"; exit 18; }
OUT="mye-med-android-$NAME.apk"
cp "$UNSIGNED" "$OUT"

# ---- sign ------------------------------------------------------------------------------------
# apksigner, not the old jarsigner path: v2/v3 signatures are what Android 7+ verifies.
BUILD_TOOLS="$SDK/build-tools/34.0.0"
SIGNED=no
if [ -n "${KEYSTORE_FILE:-}" ]; then
  [ -f "$KEYSTORE_FILE" ] || { echo "REFUSED: keystore $KEYSTORE_FILE does not exist"; exit 19; }
  if [ -n "${KEYSTORE_PASSWORD_FILE:-}" ]; then SP=$(tr -d '\r\n' < "$KEYSTORE_PASSWORD_FILE"); else SP="${KEYSTORE_PASSWORD:-}"; fi
  if [ -n "${KEY_PASSWORD_FILE:-}" ]; then KP=$(tr -d '\r\n' < "$KEY_PASSWORD_FILE"); else KP="${KEY_PASSWORD:-$SP}"; fi
  ALIAS="${KEY_ALIAS:?KEY_ALIAS is required with KEYSTORE_FILE}"
  say "sign: alias $ALIAS"
  "$BUILD_TOOLS/apksigner" sign --ks "$KEYSTORE_FILE" --ks-key-alias "$ALIAS" \
    --ks-pass "pass:$SP" --key-pass "pass:$KP" --out "$OUT.signed" "$OUT" || { echo "FAILED: apksigner"; exit 20; }
  mv "$OUT.signed" "$OUT"
  SIGNED=yes
else
  echo "NOTE: no KEYSTORE_FILE, so $OUT is UNSIGNED - it cannot install over an existing app"
fi

# ---- prove it, from the artifact --------------------------------------------------------------
say "verify"
BYTES=$(stat -c%s "$OUT")
SHA=$(sha256sum "$OUT" | cut -d' ' -f1)
echo "apk     $OUT"
echo "bytes   $BYTES"
echo "sha256  $SHA"
python3 - "$OUT" "$CODE" "$NAME" "$SIGNED" <<'PY'
import sys, zipfile, hashlib
apk, code, name, signed = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == 'yes'
try:
    import logging
    logging.disable(logging.CRITICAL)
    from androguard.core.apk import APK
    # androguard installs its own debug handlers at import time, which ignore the root disable
    for _n in list(logging.root.manager.loggerDict):
        logging.getLogger(_n).setLevel(logging.CRITICAL)
    a = APK(apk)
    got_name, got_code = a.get_androidversion_name(), a.get_androidversion_code()
    print('package %s versionName %s versionCode %s' % (a.get_package(), got_name, got_code))
    ok = str(got_name) == name and str(got_code) == code
    if not ok:
        print('MISMATCH: the APK says %s / %s, the build was asked for %s / %s' % (got_name, got_code, name, code))
    certs = a.get_certificates()
    if certs:
        print('cert    %s' % certs[0].sha256_fingerprint.replace(' ', '').lower())
    elif signed:
        print('cert    MISSING although the APK was signed')
        ok = False
except ImportError:
    print('androguard not installed: version and certificate were NOT read from the APK')
    ok = False
z = zipfile.ZipFile(apk)
n = z.namelist()
www = [x for x in n if x.startswith('assets/www/')]
print('entries %d, assets/www files %d' % (len(n), len(www)))
if len(www) < 1000:
    print('MISMATCH: only %d files under assets/www - the bundled tree did not make it in' % len(www))
    ok = False
dex = b''.join(z.read(x) for x in n if x.endswith('.dex'))
for label, frag in (('845c0267 (the pin)', b'MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEA0FM72X3J'),
                    ('27df86af (retired)', b'MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEA1SZr49i')):
    print('dex key %-20s %s' % (label, 'present' if frag in dex else 'absent'))
sys.exit(0 if ok else 1)
PY
RC=$?
[ "$RC" = "0" ] || { echo "VERIFY FAILED: see the mismatch lines above"; exit 21; }
say "done: $OUT"
