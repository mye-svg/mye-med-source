# What is actually shipped on Windows (recovered)

Extracted from the shipped packages on 2026-12-08, because the repo's build source does not match them.

- `main.js` - from `mye-med-windows-setup-9.0.43.exe` (NSIS installer, app.asar).
- `main-store.js` - from `MYE_N-9.0.43-x64.msix` (Microsoft Store package). Differs from `main.js` by three
  lines only: `setupUpdater()` returns early, because the Store updates the shell itself.
- `preload.js`, `package.json`, `assets/offline.html` - identical in both packages.

How this differs from `desktop/win-build-source-9.0.23.zip` in mye-med-installers (do not build a release from
that zip without reconciling first): the shipped shell intercepts `https` for `mye-med.pages.dev` with an 8 s
timeout and falls back to `assets/offline.html`, adds the in-app browser window (`mye-open-url`), a version
badge, and `siteVersionCheck()` that reads `version.json`'s `winver` and shows a download banner. The 9.0.23 zip
instead uses `did-fail-load` plus `freshStart()`/`killSW()` and has no version banner.

The shell carries no site copy: it always opens https://mye-med.pages.dev, so content updates need no new build.
