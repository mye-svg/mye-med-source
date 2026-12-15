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

## This is the next shell, not a record

Taken from `shipped-9.0.85` on 15 Dec 2026 and changed in two ways:

1. **One signature, not two.** The Ed25519 fallback is gone: the constant, the verifier and the
   fallback branch. `version.json` is verified with RSA-SHA256 against the pinned key, first and
   only. The published `version.json.sig` never verified against the advertised key, and a second
   signature whose private half has no durable home is a claim that fails, not a guarantee.
2. **One source for both variants.** `main-store.js` is not carried here. The MSIX/Store build
   used it, and it returned from `setupUpdater` before any check could run, so the Store build
   verified nothing at all. `win-build.yml` now packages this directory for both variants.

`shipped-9.0.85` is left untouched: it records what shipped, and rewriting it would make the
name mean something else.

## The variant line

`main.js` carries `const BUILD_VARIANT = 'installer';` near the top. `win-build.yml` copies this
directory twice and rewrites that one line to `'store'` for the MSIX tree, failing the build if the
line is not found. So the Store build's behaviour is a visible line in the file plus a guard in the
packaging step, not a silent `return;` inside `setupUpdater` — which is what it used to be, and why
the Store build verified nothing at all for a while.

The Store build does not self-update, for a product reason that does not depend on any rule
changing: **a packaged app that downloads and runs its own installer installs a second, unpackaged
copy beside itself**, and the student then has two apps, one of which the Store knows nothing
about. The Store also delivers updates to packaged apps already.

Policy was checked so nobody has to guess later: Microsoft Store Policies v7.20 (effective
22 Oct 2026), clause 10.2.5, requires install-and-update-only-through-the-Store for **game
products and Xbox** products — nothing there requires it of a non-game app. That clause may change;
the second-copy problem will not.

## Timeouts

The page proxy keeps 30 s (a real page over a slow line). Manifest and signature reads use
`fetchTimed(url, 10000)` — a few KB, and a hung read is worse than a fast refusal. The installer
download is not capped: it is a large file streamed with progress, and a timeout there would abort
an update that is working.
