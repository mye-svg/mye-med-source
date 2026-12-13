# android-app/ci

## `dex-gate.sh` runs on the artifact, not in the workflow

The gate is deliberately **not** a step in `.github/workflows/android.yml`. Adding it there
needs a token with `workflow` scope, and the owner was not asked for one. Instead the gate is
run by hand against the APK the build produced, before anything is published.

Per build:

1. build (`workflow_dispatch`, or a push that touches `android-app/**`), which leaves
   `mye-med-android-<version>.apk` in the job workspace;
2. run `bash android-app/ci/dex-gate.sh <path-to-apk>`;
3. paste that output to the person who decides; nothing publishes until they have read it;
4. only then publish.

What the gate refuses, so a green means something: a release `classes*.dex` with zero
occurrences of `version.json.rsa.sig` or `SHA256withRSA`, or any of the strings `mye_test`,
`manifest_url`, `manifest_sig_url`, `fail_rename`.

Baseline: the published 9.0.86 APK **fails** this gate (both counters are 0). Any build that is
meant to ship must be above zero on both and carry none of the forbidden strings.

Because the gate is manual it can be skipped, so it lives in the release checklist and in the
release todo rather than in the YAML. `android-workflow.yml` in this directory is a tracked copy
of the real workflow with the gate step wired in, kept for the day a token with `workflow` scope
exists; it is not the file GitHub runs.

## Two build blockers recorded on 2026-12-13

Kept here so the next person does not rediscover them:

- **The publish tag already exists.** Release `android-v9.0.86` is present as a draft holding
  `mye-med-android-9.0.86.apk`. The publish step refuses any tag that already exists, by design,
  so a build at versionCode 105 ends red at the last step. A new build needs a new version from
  `.github/android-version.json` (105 / 9.0.86 at the time of writing) and therefore a new tag.
  That file is a committed override, so the live `version.json` does not have to move first.
- **The base APK cannot be fetched from a release asset.** `make_assets.py` downloads the base
  APK and refuses it unless its sha256 equals the live `apkSha256`. The workflow passes a GitHub
  release asset URL as `MYE_PREV_APK_URL`; release assets on this private repo answer 404 to an
  anonymous fetch (tested on the draft `android-v9.0.86` asset and the published `android-v9.0.83`
  asset), while the site's own APK URL is 200 with the matching hash. Fetch the base from the
  site, or fetch the asset with a token.

## Actions minutes are not free, and a native build spends them

**A native build is dispatched deliberately, one at a time, not to see whether something works. If the free allowance is going to be spent, spend it on the build that ships.**

On 2026-12-13 the account ran out mid-day and every workflow run after 10:14 was refused before it
started ("The job was not started because recent account payments have failed or your spending limit
needs to be increased"), including android #54 and #55, which is why two fixes sat unbuilt for hours.
December to that point: Actions Linux 1,914.33 minutes ($11.49), Windows 65 minutes ($0.65), storage
465.52 GB-hours ($0.16) - $12.29 gross against $12.29 of included usage, billed $0. By repository
mye-med-media $10.79 (136 manually dispatched build-native runs at 17-30 minutes each, plus appa-verify
#3 at 1h30 and #6 at 50m), mye-med-source $1.34, mye-med-installers $0.17. Nothing in mye-med-media runs
on a schedule; it was all hand-dispatched. The allowance resets monthly, not on request.
