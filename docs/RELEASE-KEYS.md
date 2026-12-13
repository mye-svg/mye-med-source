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
