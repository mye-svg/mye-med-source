# MYE MED Android

Native WebView app. Everything it needs to open is inside the APK, so it works with no connection.

## What it does
- `MainActivity` loads `file:///android_asset/www/index.html` (bundled content) in a full-screen WebView.
- `ContentUpdater` reads `https://mye-med.pages.dev/version.json`, and when `contentZip` points at a
  newer content archive it downloads it, unpacks it into `filesDir/content` and loads from there on the
  next start. Any failure keeps the bundled copy.
- `ApkUpdater` compares `versionCode` with the installed one, downloads the newer APK into cache and
  opens the system installer through `FileProvider` (`REQUEST_INSTALL_PACKAGES`), never a browser.
- Back goes through the WebView history first, then closes the app.

## Build
`tools/make_assets.py` pulls the current site and builds the self-contained page under
`app/src/main/assets/www`. CI (`.github/workflows/android.yml`) runs it, reads `versionCode` and
`versionName` from the live `version.json`, signs with the keystore in `KEYSTORE_BASE64`
(`KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`), uploads the APK as an artifact and opens a draft release on its own tag `android-v<version>`.
It never writes to the Windows release tag `v<version>` (the exe, blockmap and latest.yml the Windows
updater reads), and it refuses to run when its own tag already exists.

Secrets to set on the repository: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`.
Without `KEYSTORE_BASE64` the build still runs and produces an unsigned APK.
