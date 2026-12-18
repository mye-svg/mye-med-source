# The two MSIX rows: what would fix them, and what that needs

Register rows WIN-msixfeed and WIN-msixnoverify. Both are artefact problems, not open code: the
shipped package is v9.0.43, and the current tree cannot produce it, because main-store.js declares
STORE_BUILD = true and returns from setupUpdater before electron-updater is even required.

## WIN-msixfeed - the Store build updates from a feed that does not exist

Shipped bytes: main.js hardcodes setFeedURL to
https://github.com/mye-svg/mye-med/releases/download/win-latest, while the package's app-update.yml
names https://github.com/mye-svg/mye-med-installers/releases/download/win-latest. The first URL
returns 404, so a Store install can never update itself.

What fixes it: rebuild the Store package from the current tree, where the Store shell does not run an
updater at all, and publish that build. The stale hardcoded feed disappears with the rebuild rather
than being patched in the shipped artefact.

## WIN-msixnoverify - the Store build installs whatever the feed serves

Shipped bytes: mm-restart calls autoUpdater.quitAndInstall(true, true) with no _updVerified flag, no
signedManifest() and no sha512 comparison. Both EXE builds carry the Ed25519 manifest check and the
sha512 gate; the MSIX build carries neither.

What fixes it: the same rebuild. If a Store build ever does update itself, it must take the EXE
path - verify the signed manifest, compare sha512, and refuse on mismatch - before quitAndInstall.

## What the rebuild needs

1. A Windows build host. GitHub Actions cannot start on this account until the billing year resets on
   1 January 2027, so this is a local build (or a paid minute pack) until then.
2. The Store publisher identity the existing package carries: CN=D998CF7D-D70D-46BD-B1C2-8C1610D42885.
   A package signed with a different identity cannot replace it in the Store.
3. A decision to publish a new MSIX version. Nothing here publishes itself, and 9.0.86 in circulation
   is never the published MSIX - the Store version stays 9.0.43 until someone publishes.

Until all three exist, these two rows stay red and no code change closes them.
