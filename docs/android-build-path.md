# The Android build path is android-app/tools/make_assets.py in this repo

16 Dec 2026. Written because four copies of the Android tree exist on the lane's boxes and a
build-time refusal is only worth what the path that actually builds is worth.

THE BUILD PATH: `/tmp/src/android-app` - the copy inside this repo, on branch `build`, whose
`tools/make_assets.py` assembles `app/src/main/assets/www` from the live site and whose
`app/build.gradle` produces the APK. This is the only tree that may build a shipped APK.

THE COPIES THAT ARE NOT THE BUILD PATH, and must not be built from:
- `/tmp/android-src` - a source drop from 9 Dec 2026, no git history.
- `/tmp/andp/android-app` - a partial copy, no `tools/make_assets.py` at the same path.
- `/downloads/android-src-main` - Java sources only (`MainActivity.java`, `LocalServer.java`
  and siblings), not an app tree.

Each of those carries a `NOT-THE-BUILD-PATH.txt` beside it saying so, so nobody builds from a
copy because it looked newer.

WHY IT MATTERS TODAY: the served APK was assembled from the 13 December snapshot, and its
`assets/www/index.html` carries no `/js/err.js` tag and no `assets/www/js/err.js` member - so
Android has never reported a single runtime error while the site, the bot and Windows all have.
`make_assets.py` now refuses a build whose page lacks the tag, inlines the site's reporter into
the assembled page (a separate `src` does not resolve under `file://`, so a copied file would be
a reporter that never runs), and reads the assembled page back to refuse if the inlined body is
missing.
