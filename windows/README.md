# Windows build (portable + in-app self-update)

The Windows app is a thin Electron shell that loads `https://mye-med.pages.dev`.
It is shipped as an electron-builder **portable** exe. NSIS *installer* targets
cannot be built here: electron-builder on Linux refuses with `wine is required`.

## What the shell does about updates

`main.js` (inside `resources/app.asar`) has two paths:

1. `autoUpdater` (electron-updater) with a **generic** feed at
   `https://mye-med.pages.dev/exe`. The GitHub repo is **private**, so a direct
   `github.com/.../releases/download/...` feed can never be read by the app; the
   feed must go through the Pages proxy (`/exe/<asset-name>`).
2. `selfUpdate()` — the path that actually works without an installer:
   - reads `version.json`, compares `winver` with `app.getVersion()`
   - downloads `version.json.exe` inside the main process (`net.fetch`) to `%TEMP%`
   - verifies **size and md5** against `winsize` / `winmd5` from `version.json`
   - writes a `.cmd` that waits for the app to exit, copies the new exe over
     `PORTABLE_EXECUTABLE_FILE`, and starts it again
   - quits the app, so it reopens on the new build

Progress is shown in a small in-app toast (`#mm-sup`), no browser is opened.

## Rebuilding a release

1. Take the previous `win-unpacked` tree (from the last portable zip or by
   extracting the published exe with `7z x`), or the `mye-med-windows-portable-*.zip`
   asset of a release.
2. Bump the version inside the asar (see `patch_asar_version.py`).
3. Make sure `resources/app-update.yml` exists:
   ```yaml
   provider: generic
   url: https://mye-med.pages.dev/exe
   updaterCacheDirName: mye-med-updater
   ```
4. Build the portable target with `electron-builder --prepackaged win-unpacked --win portable`
   (config in `electron-builder.json`; set `directories.output` and the artifact name).
   Expect ~5 minutes: the app tree is ~377 MB and is LZMA-compressed to ~100 MB.
   Run it detached (`setsid nohup ... &`) and poll the log; a foreground call is
   capped at 120 s.
5. Upload the exe to a release, then point `version.json` at it:
   `exe`, `winsize`, `winmd5`, and bump `content`. Deploy the site.

## Asset naming and the `/exe/` proxy

`functions/exe/[[path]].js` resolves an asset name in this order:
tag `v<version>` taken from the file name, then the newest 20 releases by name.
Results are cached 5 minutes per worker instance, so a freshly uploaded asset can
404 for up to 5 minutes. To be deterministic, upload versioned assets into the
matching `v<version>` release.

## Notes

- `app.getVersion()` comes from `package.json` inside `app.asar`; that is also
  what the site reads from the user agent (`mye-med/<version>`) and what the
  update checks compare.
- The first update of an old build (before `selfUpdate` existed) still needs one
  manual download and run. Every update after that is automatic.
