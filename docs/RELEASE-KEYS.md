# Release keys

`version.json` is the manifest every client reads. It is signed twice, and the
public keys ship next to it on the site, so a client (or anyone) can verify the
manifest before trusting a download URL or a hash inside it.

| purpose | signature file | public key file | algorithm | SPKI sha256 |
| --- | --- | --- | --- | --- |
| manifest | `version.json.sig` | `version.json.pub` | Ed25519 | `209159e358506add1e32cf295b5f478e9776bf09fdde43f3636db6bc28b058c7` |
| manifest | `version.json.rsa.sig` | `version.json.rsa.pub` | RSA-3072 / SHA-256 | `27df86af73ebd9a0ac1f674814212d07773d9668e6d419b9fab59154c80d6159` |

The private keys are not in this repository and never go into a deploy tree.

## Rules

1. **Sign after the last edit to `version.json`, never before.** A signature over an
   older byte sequence verifies against nothing, and the client treats the manifest
   as unsigned.
2. **The public key files on the site must be the current keys.** Shipping a
   signature made with the new key next to the old public key fails exactly like a
   missing signature.
3. `winsha512` is **hex** in `version.json` (the app compares hex digests), while
   `sha512` in `latest.yml` is **base64**. They are different fields with different
   formats; do not copy one into the other.
4. A release is only done when `node scripts/verify-release.mjs` prints
   `RELEASE VERIFIED` against the public site. It pins both keys by fingerprint, so a
   swapped key is a failure rather than a pass.

## Verifying a release

```
node scripts/verify-release.mjs                     # the live site
node scripts/verify-release.mjs --base http://localhost:8788
node scripts/verify-release.mjs --allow-any-key     # diagnosis only: skips key pinning
```

It checks, in order: the manifest is readable and its version fields print, both
public keys match their pinned fingerprints, both signatures verify over the exact
manifest bytes, a manifest with one byte flipped is rejected, and the `exe` and
`apk` the manifest names download and hash to the `winSha256` / `apkSha256` it states.

## Unpublished native Android builds that exist as GitHub releases

Two native Android builds sit in `mye-svg/mye-med` as GitHub releases:

| release tag | asset |
| --- | --- |
| `v9.2.89-native` | `mye-n-native-9.2.89.apk` (55,076,548 bytes) |
| `v9.2.88-native` | `mye-n-native-9.2.88.apk` |

**Nothing points at them.** `version.json` (`androidver`, `apk`), the site's download
button and the in-app updater all serve `mye-med-android-9.0.86.apk`, built from
`android-app/` in this repo. The native line is a separate app that has never run on a
real device.

**Why they are a hazard, not just clutter:**

* They use the **same package name** (`com.medmaster.app`).
* They are signed with **the same key** as the published app: certificate
  `CN="MOHAMMED YOUSSEF "`, SHA-256 `B3:5E:B2:52:F8:8C:24:8E:18:1A:E1:3F:0D:BD:AF:56:80:8B:4B:CE:D9:E2:3E:F2:6E:63:80:86:73:2B:0D:01`.
  That fingerprint was read from the **published 9.0.86 APK**; the native asset could not
  be downloaded without credentials to compare byte for byte, so the same-key claim rests
  on the recorded signing key rather than a check of those two files.
* Their `versionCode` (220 at 9.2.89) is far above the published app's (105).

So anyone who installs one over the published app **replaces it silently**, and the student
lands in an app that does not read the old app's `localStorage` or `files/content`: no
bookmarks, no progress, no signed-in account. That reads as "the app broke", not as "a
different app was installed".

**Decision (13 Dec 2026):** the native line does not ship. The published app is the
WebView build from `android-app/`, and the manifest-signature check goes there. Deleting
the two releases needs the owner's approval and has not been asked for yet.

To check a build before trusting it: extract the signing certificate and compare the
SHA-256 fingerprint with the one above.

## Ed25519 rotation (15 Dec 2026)

The published `version.json.sig` (64 bytes) did not verify against `version.json.pub`
(SPKI sha256 `209159e3…`) over the served manifest — measured on 15 Dec, and it also failed
over the previous 9.0.86 manifest, so it was not merely one version behind. The RSA path was
unaffected: `version.json.rsa.sig` verifies against the pinned `27df86af…` key, and the
shipped Windows shell checks RSA first and only falls back to Ed25519 when RSA fails.

Because the fallback was dead for every shell carrying the old key, the key was rotated
rather than searched for:

| item | value |
| --- | --- |
| new Ed25519 key | `/home/sandbox/.mye/manifest-ed25519-2026-12-15.pem` (0600) |
| new public key | `/home/sandbox/.mye/manifest-ed25519-2026-12-15.pub.pem` |
| SPKI sha256 | `beba891ff86aa9aade8f3ed6278ae2104b2c900b201cf6a6e7a75ed6c7c88114` |
| SPKI base64 (what a shell embeds) | `MCowBQYDK2VwAyEAzhS8gjpXtJaDPuNIqSoaxUAeyiYml21rWLO4HTSEpXw=` |

To ship it: publish that public key as `version.json.pub`, publish `version.json.sig` made
with the new private key over the exact served bytes, and replace the constant
`MANIFEST_ED25519_SPKI_B64` in the next Windows build. That constant currently exists in one
place only — `desktop/shipped-9.0.85/main.js:109` — and `win-build.yml` packages
`desktop/shipped-9.0.43` for the Store variant, whose `main-store.js` returns early in
`setupUpdater` and verifies nothing. The RSA path stays first and unchanged.

The vault cannot hold this key: `vault create --password-path` refuses more than 128
characters and the PEM in base64 is 160. It lives in `/home/sandbox/.mye/`, the same place
`RELEASE-RESIGN.md` names for the other manifest keys.
