#!/usr/bin/env bash
# Plain-JVM test of ContentUpdater.apply(): no Android SDK, no emulator, real directories.
#
# The only stand-ins are the Android classes apply() touches (Context with real directories and
# in-memory preferences, Log, Base64, Handler, Looper). The zip is served over a real local HTTP
# server and hashed by the same Net code the app uses, so the update path under test is the
# committed one, not a mock of it.
#
# usage: JAVA_HOME=<jdk17> bash android-app/ci/jvm/run.sh
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
APP=$(cd "$HERE/../.." && pwd)
JAVAC=${JAVA_HOME:+$JAVA_HOME/bin/}javac
JAVA=${JAVA_HOME:+$JAVA_HOME/bin/}java
JSON_JAR=${JSON_JAR:-/tmp/json.jar}
OUT=$(mktemp -d)
BASE=$(mktemp -d)

[ -x "$(command -v "$JAVAC")" ] || { echo "run.sh: no javac (set JAVA_HOME)" >&2; exit 2; }
[ -f "$JSON_JAR" ] || curl -fsSL -o "$JSON_JAR" \
  https://repo1.maven.org/maven2/org/json/json/20240303/json-20240303.jar || exit 2

"$JAVAC" -nowarn -encoding UTF-8 -d "$OUT" -cp "$JSON_JAR" \
  $(find "$HERE/stubs" -name '*.java') \
  "$APP/app/src/main/java/com/medmaster/app/ContentUpdater.java" \
  "$APP/app/src/main/java/com/medmaster/app/Net.java" \
  "$HERE/ApplyJvm.java" || { echo "run.sh: does not compile" >&2; exit 2; }

"$JAVA" -Dmye.base="$BASE" -cp "$OUT:$JSON_JAR" com.medmaster.app.ApplyJvm
rc=$?
chmod -R u+rwX "$BASE" 2>/dev/null
rm -rf "$OUT" "$BASE" 2>/dev/null
exit $rc
