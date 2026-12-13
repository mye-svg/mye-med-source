# Re-signing the release manifest (open item)

## What is broken right now

`https://mye-med.pages.dev/version.json` does not verify against the signature files
served next to it:

| check | result |
| --- | --- |
| `version.json.pub` fingerprint | `845c0267ee7b52fe…` — an **old** key, not the pinned Ed25519 key |
| Ed25519 signature over the manifest bytes | does not verify |
| RSA signature over the manifest bytes | does not verify |
| `exe` / `apk` sha256 vs the manifest | both match (the artifacts are fine) |

Measured with `node scripts/verify-release.mjs` against the live site on 13 Dec 2026,
and reproduced against the identical local bytes (sha256 `1a650de0…`), so this is a
stale signature, not a serving artifact.

## Blast radius: nothing installs itself

`main.js` gates the install on the signature, in two places:

* `autoUpdater.on('update-downloaded')` calls `signedManifest()`. With no valid
  manifest, `want` is empty, `good` stays false, it writes
  `update rejected: manifest signature or sha512 check failed` to
  `%APPDATA%/MYE_N/updater.log` and returns. `_updVerified` is never set.
* `app.on('mm-restart')` only calls `quitAndInstall` when `_updVerified` is true, and
  `autoInstallOnAppQuit = false`.
* The second path (`siteVersionCheck` → `selfUpdate`) also needs `signedManifest()`
  and shows the toast "تحديث مرفوض: الماني‌فست غير موقّع".

So a 9.0.85/9.0.86 desktop install downloads nothing it will accept. The Windows
installer still downloads from `/exe/` by hand, and the site still loads live.

## Keys

Private keys (never in the repo, never in a deploy tree):

* `/home/sandbox/.mye/ed25519-private.pem` — SPKI sha256 `209159e358506add1e32cf295b5f478e9776bf09fdde43f3636db6bc28b058c7`
* `/home/sandbox/.mye/manifest-rsa3072-private.pem` — SPKI sha256 `27df86af73ebd9a0ac1f674814212d07773d9668e6d419b9fab59154c80d6159`

The two public keys must be regenerated from these and shipped as `version.json.pub`
and `version.json.rsa.pub`. The current `version.json.pub` is not from this key pair.

## Procedure

1. **Freeze the manifest.** No edit to `version.json` after step 2 begins. Bump
   `content` (and `version*` if this is a release) *before* signing.
2. **Sign the exact bytes** of `version.json`, in place, no re-serialisation:
   * Ed25519 → `version.json.sig`
   * RSA-3072 / SHA-256 → `version.json.rsa.sig`
   * Export both public keys → `version.json.pub`, `version.json.rsa.pub`
3. **Verify before publishing** — this part is testable:
   ```
   cd <tree> && python3 -m http.server 8788 &
   node scripts/verify-release.mjs --base http://localhost:8788
   ```
   It must print `RELEASE VERIFIED` with both key fingerprints matching the pins.
4. **Publish** through `tools/deploy/publish.sh` (the only supported path).
5. **Verify after publishing:** `node scripts/verify-release.mjs` against
   `https://mye-med.pages.dev` must print `RELEASE VERIFIED`.
6. **Verify on a real client**, which is the only step that tests the app's own path:
   open the app, wait for the 3-minute check (or restart), then read
   `%APPDATA%/MYE_N/updater.log`. There must be **no** `update rejected` line, and the
   update toast must appear.

## Can step 6 be known before publishing?

**No, not for the app's runtime path.** `APP_HOST` is hardcoded to
`mye-med.pages.dev`, so the packaged app can only be pointed at production. What can
be proven in advance is the crypto (step 3) and the artifact hashes; what cannot is
that the packaged app's `net.fetch` + cache behaves the same as the verifier's.
State that plainly when scheduling this: it is a publish-then-observe change, so it
belongs in a calm window, not in a batch with other changes.

## Rollback

Keep the current `version.json`, `version.json.sig`, `version.json.rsa.sig` and the
two public key files before touching them. Restoring those four files returns the
site to today's state (signature present but not valid, so no automatic install).
That is a known state, not a worse one.

## Also true, and easy to trip over

`winsha512` in `version.json` is **hex** (the app compares hex digests).
`sha512` in `latest.yml` is **base64**. Different fields, different formats.
