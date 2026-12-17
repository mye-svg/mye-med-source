# Client-side pack hash: the only place the statement can honestly be made

Status: designed, not built. Needs its own cycle, its own behavioural proof and a one-line
revert. Nothing in this note is deployed.

## Why

A paid publish cannot be verified the way every other publish is. `_redirects` line 56 maps
`/paid-packs/*` to `/dl/_blocked` with a 302 for every caller, including a Function reading
it through `env.ASSETS`, so nothing on the platform can read a paid pack's bytes back to
hash them. What we can say today, and must always say in exactly these terms:

> the deployment's manifest proves the pack and member we shipped are the sha we meant to
> ship; it does not prove Cloudflare served a byte-identical body, because nothing on this
> platform can read a paid pack back.

The one party that can hash the bytes a student actually receives is the app that downloaded
them. That turns "we shipped the right bytes" into "this device holds the right bytes", which
is the statement a paid product needs.

## Where it goes

`js/app.js`, in `packInstall(pk, onprog)` (around line 1656). The download path already has
the pieces to hang it on:

- `packURL(pk)` / `PACKBASE` build the zip URL; `packIdentity(pk)` keeps the installed
  identity in `localStorage["packid:<pk>"]`; `packStaleCheck(pk)` compares that identity with
  the release.
- The pack bytes land in the IndexedDB store opened in `js/app.js` (`indexedDB.open("medmaster",1)`).
- The gate runs first (`window.MyeTrial.gate(_gk)`), so a hash check sits after the gate and
  before the store write, which is the only ordering that matters.

The expected sha ships in the index the app already fetches: `data/paid-shas.json` carries
`packs[<name>].sha256` and `members[<member>].sha256`, written from the tree immediately
before every upload by `tools/deploy/paid_shas.py`.

## Two conditions that decide whether this protects or hurts a student

1. **A mismatch must never take away a pack that already works.** If a good pack is installed
   and the new download mismatches, the app keeps the installed pack, reports the pack and the
   member, and does not delete or disable what is on the device. Refusing a bad download is
   the goal; leaving a student with nothing because a download was truncated is the failure
   mode of getting this wrong.
2. **The check runs on the pack the app will actually read**, not on a temp file that a later
   step copies over. A hash of the right bytes in the wrong place is the same false proof in a
   different costume.

## Behavioural proof before it ships

Four steps, each observed rather than asserted:

1. a good pack installs and opens, with the hash check on;
2. a deliberately truncated download is refused, and the previously installed pack still
   opens;
3. a mismatched pack reports which pack and which member failed, and the report names a
   member rather than only the pack;
4. with no network, an installed pack still opens and the check does not block it.

## What this proves, and what it must never be called

The app fetches the expected shas from the same host that serves the packs, so anyone able to
substitute a pack could substitute the manifest with it. The check therefore proves that a
download is **whole and is the one we shipped**. It does not prove the server is honest, and it
must never be described as protection against a compromised server. What it does protect
against is the fault that actually happens: a truncated download, a corrupted one, or a stale
pack mixed with a newer index.

The stronger statement needs a sha that travels with the app build rather than from the host.
That is a bigger change with a rotation cost on every content release. Not now — and until it
exists, tonight's version must not borrow the stronger claim in any report, panel line or
message.

## Revert

One line: remove the call to the hash check inside `packInstall`, leaving the download path
exactly as it is today. The expected shas in `data/paid-shas.json` can stay; they are inert
without the check.
