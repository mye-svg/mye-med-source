# The published verification material (corrected 13 Dec 2026)

> **Correction, 14 Dec 2026.** The RSA row below says the pair cannot verify. It can. Measured on the
> live site that day: `version.json.rsa.sig` is 512 characters of **base64**, which decode to a
> 384-byte signature, and it verifies under the 3072-bit key in `version.json.rsa.pub` (SPKI
> `27df86af…`). `512` was the length of the text, not of the signature, which is the same
> byte-count mistake this document was written to correct. `tools/deploy/verify_manifest_hashes.py`
> checks both signatures on every deploy, and the RSA one passes. The `version.json.pub` staleness
> below is the part that was real.

## What is actually wrong

Earlier the same night this document said the desktop update path was blocked. **That was
wrong**, and it came from a verifier that checked the signature against the `.pub` file
served on the site instead of the key the app pins. The corrected picture:

| check | result |
| --- | --- |
| key the app pins (`UPDATE_PUBKEY_SPKI` in `main.js`) | `209159e3…` (`IJFZ41hQ…`) |
| `version.json.sig` under **the app's pinned key** | **verifies — the app accepts the manifest** |
| `version.json.pub` served on the site | `845c0267…` (`hFwCZ+57…`) — an **old** key |
| `version.json.sig` under the served `.pub` | fails, because the served `.pub` is stale |
| `version.json.rsa.pub` | `27df86af…` (`J9+Gr3…`) — the pinned RSA key |
| `version.json.rsa.sig` | **512 bytes** — a 4096-bit signature, but the served key is 3072-bit (384-byte signatures). The pair cannot verify, and the app does not use RSA at all. |

So the client works and the published verification material does not. Nothing needs
re-signing; two small things need fixing:

1. **Publish `version.json.pub` as the key the app pins** (`209159e3…`). It is public
   material; serving the old one makes every outside verifier read a key that cannot work.
2. **The RSA pair is inconsistent**: signature from a 4096-bit key, public key 3072-bit.
   The app never reads it, so either re-sign it with the pinned 3072 key or drop it.

## Why this matters anyway

The app is fine; anyone auditing the release from outside is not. A student, a reviewer or
an antivirus vendor who checks the manifest with the material the site publishes gets
"signature invalid" and concludes the release is tampered with. The fix is a file whose
content is already public.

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
