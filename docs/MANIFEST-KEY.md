# The update-manifest key: where it lives, how it is restored, how it is rotated

`version.json` is what tells every installed app whether an update exists. The apps refuse a
manifest whose `version.json.rsa.sig` does not verify against an RSA-3072 key compiled into them.
If that key is lost, no app can be updated until a new build carrying a new key is installed by
hand, on every surface.

That happened on 18 Dec 2026: the private half of `27df86af…6159` was in a temporary working
environment and did not survive a sandbox restart. It was searched for in both repos' history, every
archive from 14–16 Dec, the old deploy trees and the vault under every name, and it is gone.

The same night the pin went back to the key made on 12 Dec, `845c0267…b983`, whose private half was
still on the box — found in the second sandbox's home, which is a separate filesystem from the
first: a search of one home is not a search of the box. It signs and verifies today, it is the key
that signed the published 9.0.85 manifest, and the site already serves its public half as
`version.json.pub`. So the rotation is: no new key, the 12 Dec key, pinned everywhere and backed up
properly this time.

## Was the key ever somewhere we cannot account for?

That is the only question that decides whether a key may be reused, and it is answered from the
record, not from convenience:

* `845c0267` was created 11 Dec 23:37, written by the vault to `~/.vault/mye-update-signing/`
  (mode 0600) and used from there. It never entered either repo (no private-key block in either
  history), never sat in a deploy tree or an archive, and never left the box except as an encrypted
  asset on the private release. Its only other copy on the box, `/tmp/sigchk/foreign.pem`, is a
  different key (`8356b6f4…`) made for the wrong-key test.
* `27df86af` was created 13 Dec into `/home/sandbox/.mye/` on a box that did not keep its home, and
  no copy of it exists anywhere. Convenient or not, a key with no copy is retired by definition.
* The old `.enc` at `/home/sandbox/mye-backups/` does **not** open with the passphrase stored beside
  it (`bad decrypt` under pbkdf2, md5 and sha256 derivations). An unopenable backup is not a backup,
  and that is how a key that "was backed up" still died.

## Where the pins are (all four must change together)

The pinned key since 18 Dec 2026 is `845c0267ee7b52fe4aa3ba3deca1752bc898ba4b805c3eff75df0deec9c1b983`
(RSA-3072). `tools/deploy/sign_manifest.sh` takes the pin as an argument and refuses to sign with a
key that does not match it.

| surface | file | constant |
| --- | --- | --- |
| Android (native, shipped) | `mye-med-media/android-native/app/src/main/res/raw/update_key.pem` | read by `UpdateTrust`, plus `UpdateTrust.KEY_FP` |
| Android (WebView app) | `mye-med-source/android-app/…/ContentUpdater.java` | `MANIFEST_PUBKEY_B64` |
| Android (App A) | `mye-med-media/appa/…/ContentUpdater.java` | `MANIFEST_PUBKEY_B64` |
| Windows | `mye-med-source/desktop/build-next/main.js` | `MANIFEST_PUBKEY_PEM` |

`desktop/shipped-9.0.85` also contains a key. It is a record of what shipped and is never edited.

## Where the key lives (after a rotation)

A private key must survive the machine it was made on. The vault cannot hold one — `vault create
--password-path` refuses anything over 128 characters and an RSA-3072 PEM is ~2.5 KB — so the key
is stored encrypted, and only the passphrase is in the vault:

1. **Passphrase** — vault login `mye-manifest-key-passphrase`, password field. 64 characters,
   generated and never printed; it is written into the vault from a file, never typed into chat.
   Reading it back out needs the user's one-time "allow sandbox use" for that item.
2. **Encrypted key** — release `manifest-key` on the **private** `mye-svg/mye-med-media` repo,
   asset `manifest-key-845c0267ee7b52fe.pem.enc` (2654 bytes, PKCS#8 + AES-256-CBC). Useless
   without the passphrase, and it survives this box dying.
3. **Working copy** — `/home/sandbox/.mye/manifest-845c0267.pem`, mode 0600. `/home/sandbox`
   survives sandbox restarts; `/tmp` does not, and that is exactly how the last key was lost.

Proven on 18 Dec, not assumed: the asset was downloaded back from the release, decrypted with the
vault passphrase in a clean `HOME`, and the derived public half was `845c0267…b983`; a signature made
with that restored copy verified against the published public key.

## Restore

```bash
# 1. the encrypted key, from the private repo
gh release download manifest-key -R mye-svg/mye-med-media -p 'manifest-key-*.pem.enc' -D /tmp/k
# 2. the passphrase, out of the vault and into a file only this command reads
tools vault write-file --name mye-manifest-key-passphrase --key password --return-channel app_chat --json | jq -r .path > /tmp/k/pp
# 3. decrypt to the working location
openssl pkcs8 -in /tmp/k/manifest-key-*.pem.enc -passin file:/tmp/k/pp -out /home/sandbox/.mye/manifest-key.pem
chmod 600 /home/sandbox/.mye/manifest-key.pem && rm -rf /tmp/k
# 4. prove it is the key the apps pin
openssl pkey -in /home/sandbox/.mye/manifest-key.pem -pubout -outform DER | sha256sum
```

## Rotate (one run, in this order)

The order matters: the apps must be able to accept the new key **before** the site starts signing
with it. Until the new builds are installed, the old apps refuse a new-key manifest — which is the
state they are already in, so nothing regresses while it waits.

Two decisions taken on 18 Dec 2026, both forced by the four pins:

- **versionCode goes past whatever is installed** (9.0.96 at the time of writing), so the manual
  install is the only tap: a build that then offers an update on top of itself is a second tap for
  no reason.
- **Windows ships in the same release.** The toast that started this was the Android app, but that
  only says where it was noticed: once the manifest is signed with the new key, any surface still
  pinning `27df86af…` rejects it, so Windows with the old pin stops updating the moment the
  manifest is re-signed.

```bash
# 1. new key, passphrase-encrypted, passphrase straight into the vault
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out /tmp/nk.pem
FP=$(openssl pkey -in /tmp/nk.pem -pubout -outform DER | sha256sum | cut -d' ' -f1); echo "$FP"
openssl pkcs8 -topk8 -v2 aes-256-cbc -in /tmp/nk.pem -out /tmp/manifest-key-$FP.pem.enc \
  -passout file:/tmp/nkpass          # /tmp/nkpass written by the vault, never printed
#    (vault: create login mye-manifest-key-passphrase with generate_password, then write-file)
gh release create manifest-key /tmp/manifest-key-$FP.pem.enc -R mye-svg/mye-med-media \
  --title "manifest key (encrypted)" --notes "SPKI $FP — restore steps in docs/MANIFEST-KEY.md"
install -m 600 /tmp/nk.pem /home/sandbox/.mye/manifest-$FP.pem; rm -f /tmp/nk.pem

# 2. the four pins, from the new public half
openssl pkey -in /home/sandbox/.mye/manifest-$FP.pem -pubout -out /tmp/nk.pub
#    res/raw/update_key.pem  <- /tmp/nk.pub            (android-native)
#    MANIFEST_PUBKEY_B64     <- base64 of the DER      (android-app, appa)
#    MANIFEST_PUBKEY_PEM     <- /tmp/nk.pub            (desktop/build-next)

# 3. build both apps with the new pin, publish them, and he installs each once by hand

# 4. only after he confirms both installs: sign the manifest and deploy
tools/deploy/sign_manifest.sh <deploy tree> /home/sandbox/.mye/manifest-$FP.pem "$FP"
tools/deploy/pages_deploy.sh <deploy tree> mye-med
tools/deploy/verify_published_manifest.sh "$FP"          # the gate, against the live bytes
```

## The rule this failure bought

The signing tool is **in the repo**, with the key path and the pin as arguments, and it verifies the
signature it just wrote against the published public key before exiting 0
(`tools/deploy/sign_manifest.sh`). The deploy is not finished until
`tools/deploy/verify_published_manifest.sh` has fetched the published `version.json`, its signature
and its public key and verified them over the bytes the site is actually serving.

A pipeline that cannot check its own signature is how a manifest came to be served with one that
does not verify — twice in three days: an empty `.rsa.sig` on one deploy, and a non-empty one that
fails on the next.
