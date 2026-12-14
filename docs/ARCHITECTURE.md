# MYE_N architecture

**The gates were never on the path.** From 2026-12-12 23:55Z until 2026-12-14 11:50 the publish script
could not complete, so every deploy in that window went around it through a direct `wrangler` call and
no gate ran at all; nothing failed when they were bypassed, and fifteen checks that measured something
other than the thing they claimed were found that day by people reading pages, not by any gate. A
deploy now refuses a tree that carries no fresh gate stamp, and this document is enforced by a workflow
rather than recommended by a prompt.

**And when a gate finally got onto the path, it was written against the wrong root.** The first version
of the docs gate listed `js/`, `css/`, `index.html`, `functions/` as the app, but in this repository the
app lives under `site/`, so not one pattern ever matched. It printed `docs gate: ok` on a commit that
changed `site/js/app.js` and examined nothing. That is the same fault as the fifteen, committed inside
the check built to stop them, and it is the reason for the rule below.

**A check that names paths is proved against the real tree by constructing the case that should fail and
watching it fail**, never by reasoning from the file that defines the patterns. A pass that does not say
what it examined is not a pass. `tools/deploy/test_docs_gate.py` is that proof for this gate: eight
cases in a scratch repository, including the one that shipped broken.

Read section 13b before trusting any count in this repository.

What exists, what each piece owns, what it may not touch, and how a change to it is proven.

Read this before writing code in this repository. It is not a plan and not a template. Every line
below was taken from the repository or from the live system on 2026-12-14, and where a piece could
not be found in either place it is listed in section 14 instead of being filled in.

Rules for the reader:

- If your change moves a boundary described here, update this file in the same commit.
- If this file and the live system disagree, the live system is what users have. Say so in your
  report rather than editing the file to match your assumption.
- Section 13 lists things nobody has written down. Do not invent an answer for them; ask.

## 1. The map

| Piece | Runs on | Owns | Source |
| --- | --- | --- | --- |
| Web app and site | Cloudflare Pages `mye-med` | nothing (static bytes) | repo root, section 13 |
| Site server side | Pages Functions in `site/functions/` | nothing (proxies and gates) | this repo |
| Database | Cloudflare D1, binding `DB` | accounts, sync, codes, payments | not in any repo; see 13.2 |
| Auth worker | Worker `mye-med-auth` | the D1 database | not in any repo; see 13.2 |
| Bot worker | Worker `medmaster-bot` | Telegram side, push, access checks | `bot/worker.js` |
| Admin panel | Pages `mye-ctl-02372ecdc6cf` | owner switches, codes, reports | `panel/` (and `panel-src/` in the media repo) |
| Android app | GitHub Actions build, GitHub Releases | local progress and bundled content | `android-app/` |
| Windows app | GitHub Actions build, GitHub Releases, Microsoft Store | nothing (a window onto the site) | `desktop/`, `windows/`, `mye-svg/mye-med-installers` |
| Content and packs | GitHub Releases + `/packs/` on the site | the lesson files | `tools/`, `site/packs/` |

Cloudflare account `bb4e7184eb527fd010fdcb596f4d23ff`. GitHub repositories:
`mye-svg/mye-med-source` (private, this one), `mye-svg/mye-med` (private, release assets),
`mye-svg/mye-med-media` (private, native Android and the Windows app), `mye-svg/mye-med-installers`
(public, installers).

## 2. The site (Cloudflare Pages `mye-med`)

**What it is.** The whole product for most users: https://mye-med.pages.dev. Pages project
`mye-med`, production branch `main`, no custom domain.

**Boundary.** It serves static bytes plus the Functions in section 3. It holds no user data. It has
no database binding of any kind.

**What owns the data.** Nothing on the site. Progress, accounts and codes live in D1 behind the auth
worker. Content lives in packs (section 11) and in the release assets.

**What it may not touch.** D1. The auth worker's tables. Any secret written into a client file: the
Functions read secrets from the Pages environment, and `_headers` keeps a strict Content Security
Policy in front of the whole origin.

**How a change is verified.** Four gates. The first one is not about your change, it is about whether
you are looking at the right code:

0. `tools/deploy/check_shell_drift.py` proves the shell committed in this repo is byte-identical to
   what production serves (section 13). Run it before you start.
1. `tools/gate/gate.sh <url>` runs `tools/gate/gate.py` (HTTP and content checks) and
   `tools/gate/gate_browser.mjs` (a real browser pass, console errors included). It prints
   `GATE: OK` or `GATE: BLOCKED` and exits non-zero on a block.
2. `tools/deploy/publish.sh` refuses to publish without a PASS verdict whose content fingerprint
   still matches the tree (`md5sum` over `version.json`, `sw.js`, `index.html`,
   `practical/data.json`, `practical/d/*.json`). It then runs the credit audit, the manifest hash
   check and the pack index guard (section 11).
3. After a deploy, the spot checks in `DEPLOY.md`: `/gha` returns 200, answers a Range request with
   206 and returns 401 for a tag outside its set; `/pv?f=x.mp4` returns 404 "Not found";
   `/media/manifest` returns `{"items":[]}`; `/version.json` is served `no-store`.

**Facts a build lane needs.**

- The deployment is a **full snapshot**. A file that is not in the directory you deploy is deleted
  from the site. `tools/rebuild_deploy_dir.py` rebuilds a complete mirror from the Pages API for
  exactly this reason; never deploy a hand-made partial directory.
- `site/_routes.json` keeps the hot paths out of Functions: `/packs/*`, `/practical/*`, `/dis/*`,
  `/ospe/*`, `/rad/*`, `/qp/*`, `/atlas/*`, `/atlas3d/*`, `/data/*`, `/vendor/*`, `/fonts/*`,
  `/js/*`, `/drama/*`, `/usb/*`, `/icons/*`, `/bgr/*` are served static, with no worker in front.
- `site/_headers` sets a minimal enforcing CSP, a fuller report-only CSP, `no-store` on
  `/version.json`, `private` caching plus `noindex` on `/packs/`, `/data/`, `/ospe/`, `/qp/`,
  `/ij/` and immutable year-long caching on `/js/app-*.js`.
- `/version.json` is the single manifest for every surface: `version`, `versionCode`, `versionName`,
  `apk`, `exe`, `winver`, `size`, `md5`, `winsize`, `winmd5`, `content`, and the two changelogs. It
  is signed (`version.json.rsa.sig`) and the app verifies it against a key compiled into the
  installer.

## 3. Pages Functions (`site/functions/`)

All of these are read-only proxies or gates. None writes user data.

| Route | File | What it does | What it needs |
| --- | --- | --- | --- |
| `/gha?t=<tag>&f=<name>` | `gha.js` | Streams an audio asset from a release in private `mye-svg/mye-med`. Tag must be in `stories-v1`, `sakina-v1`, `lesson-videos-drama-v1`, else 401 `{"error":"signin"}`. File name must match `^[A-Za-z0-9._-]+$`. Passes `Range` through. | `GH_MEDIA_TOKEN`, then `GH_MED_TOKEN` |
| `/lv?t=<tag>&f=<name>` | `lv.js` | Same shape for the lesson-video tags (`lesson-videos-split720-v1`, `-paramicro-v1`, `-pharm-v1`, `-patcomm-v1`, `-forgen-v1`). | same tokens |
| `/pv?f=<name>` | `pv.js` | Video proxy for `prophets-v1`. | same tokens |
| `/media/manifest` | `media/manifest.js` | Manifest for the media section. | same tokens |
| `/apk/<name>.apk` | `apk/[[path]].js` | Reads the version out of the file name, looks up tag `v<version>` and streams the asset. A **draft** release is invisible here, so a draft looks published in the repo and 404s on every phone. | same tokens |
| `/exe/<asset>` | `exe/[[path]].js` | Same for the Windows installer: tag `v<version>` from the name, then the newest 20 releases by name. Results are cached 5 minutes per worker instance, so a fresh upload can 404 briefly. | same tokens |
| `/paid-packs/*` | `paid-packs/[[path]].js` | Serves a pack only to a caller the bot worker confirms as active. Bearer token only, no query token. | calls `medmaster-bot/pay/me` |

**Why the paid packs are not under `/packs/paid/`.** `_routes.json` excludes `/packs/*` from
Functions to keep free pack traffic purely static, and Pages routes cannot carve an exception inside
an excluded splat. So the gated root sits at `/paid-packs/` and the path itself is the rule: a pack
published there is gated, and nobody has to remember a list.

**What it may not touch.** D1. It may call GitHub and the bot worker; it may not mint a session or
write an account.

**Verified by.** The gate (section 2), plus the four post-deploy probes in `DEPLOY.md`.

## 4. The database (D1)

One database, bound to the auth worker as `DB`, id `35889e52-6138-4ddf-8558-d44f825c2e25`
(read from the worker's live bindings on 2026-12-14).

**What it owns.** Accounts (email code and Google), the per-user sync payload, activation codes, and
the payment request records.

**Boundary.** Only the auth worker reads or writes it. The bot worker reaches it through a service
binding (`AUTH`) and the panel reaches it over HTTPS, both through the auth worker. No Pages
Function, no Android build, no Windows build has a D1 binding, and none should get one.

**What it may not touch.** Nothing outside its own tables. Content, packs and media are not in D1.

**How a change is verified.** There is no schema in any repository I can see (section 14.1). Until
that changes, a change to D1 is verified the only way it is possible today: through the auth worker's
own endpoints, by the panel's security audit page (`/secaudit`), whose login probe sends a quote
character as an email and fails on a `SQLITE` or `syntax error` reply, and by the account flow
exercised from the app.

## 5. The auth worker (`mye-med-auth`)

**What it is.** `https://mye-med-auth.mye-med.workers.dev`. It is the only issuer of accounts and
the only writer of D1.

**Bindings, read live on 2026-12-14.** `DB` (D1), `RL` (Durable Object namespace), and the secrets
`ADMIN_KEY`, `CODEMAIL_KEY`, `CT_SECRET`, `EMAIL_API_KEY`, `EMAIL_FROM`, `GOOGLE_CLIENT_ID`,
`PAYK`, `REGISTRATION_REQUIRED`.

**Who calls it, and how.**

- The web app: `AUTH_BASE = https://mye-med-auth.mye-med.workers.dev`, Google client id
  `763208367258-...apps.googleusercontent.com`, endpoints `/api/auth/email/start`, `/api/auth/mmt`,
  `/api/auth/delete`, `/api/pay/public`.
- The bot worker: through the `AUTH` service binding, `/internal/pk`.
- The panel: `AUTH` constant plus `/api/admin/codeemail`, which sends an activation code by email.

**What it owns.** The D1 database, the account identity, the codes, the payment records, and the
email sender.

**What it may not touch.** Page rendering, packs, the Telegram side. It has no binding to the bot's
KV or to any Pages project.

**How a change is verified.** By its callers: the app's sign-in and sync flow, the panel's
`/secaudit` login probe, and the panel's activation-code path (approve a payment request and the
code email must arrive). Source is not in the repo (section 14.1), so there is no local test.

## 6. The bot worker (`medmaster-bot`)

**What it is.** `https://medmaster-bot.mye-med.workers.dev`, the Cloudflare Worker behind Telegram
bot `@MohammedYoussefHelper_bot`. Source: `bot/worker.js`, an 11.2 MB bundled worker that carries its
data inline.

**Bindings, read live on 2026-12-14.** `KV` (`86cadc82bde646d089bcf54799da57d3`, the same namespace
the panel calls `PAIDKV`), `AI`, `AUTH` (service binding to the auth worker), `RL` (Durable Object),
and the secrets `BOT_TOKEN`, `PANEL_SECRET`, `PANEL_INTERNAL`, `ADMIN_CODE`, `WEBHOOK_SECRET`,
`VAPID_PUB`, `VAPID_PRIV`, `FCM_SA`, `PAYK`.

**What it owns.** Telegram updates, keyword answers built from app content, quizzes, the daily
question, the `/contact` relay to the owner's Telegram account, web push (VAPID) and FCM, and the
`/pay/me` access check that the site's paid-packs function calls.

**What it may not touch.** D1 directly: account and access questions go through `AUTH`. The site's
static tree: it reads content, it does not write it.

**How a change is verified.** The panel's health check against the worker, a Telegram round trip
through the commands the change touches, and the paid-access path from `/paid-packs/` (a pack must
404 for a caller the bot does not confirm).

**Size limit.** The free Workers plan caps the script around 3 MB, which is why the bot's search
index was trimmed and the bot answers from part of the content while app and site stay complete. A
change that grows the bundle needs that budget checked first.

## 7. The admin panel (`mye-ctl-02372ecdc6cf`)

**What it is.** A separate Pages project, https://mye-ctl-02372ecdc6cf.pages.dev, password
protected, with no link from the app, the site, the bot or the Windows app. Worker entry
`panel/_worker.js`, gate in `panel/functions/_middleware.js`, helpers in `panel/lib/` (`ops.js`,
`ghadmin.js`, `deploys.js`, `media.js`, `pdfman.js`, `secaudit_html.js`, `logs.js`, `ctlsig.js`,
`fflate.js`, `guide.js`).

**What it owns.** The owner's switches and the records behind them: section on/off, announcements,
forced updates, bot messages, activation codes, payment settings and requests, user reports
(`بلاغات`), the security audit page `/secaudit`, the build buttons, and the subscribers view.

**Storage.** Three KV namespaces, from `panel/wrangler.toml`: `ERRKV`
(`948f6010758d495896d37b5e63ba9c38`), `QREPKV` (`d7ea16cccc264361978c1d645ee25200`), `PAIDKV`
(`86cadc82bde646d089bcf54799da57d3`, shared with the bot). No D1.

**Boundary.** It may call the auth worker, the bot worker and GitHub, and it may write a build
request into the repo. It may not serve app content to the public, and it must stay unlinked and
unindexed.

**How a change is verified.** The panel's own health checks (site, bot, Android, Windows), the
`/secaudit` page with one Fix button per finding, and a round trip through whichever switch the
change touches. `panel/lib/deploys.js` reads deployment state, so a deploy change is verified by the
panel showing the new deployment.

**Which copy is live is not documented** (section 14.4): `panel/` here and `panel-src/` in
`mye-svg/mye-med-media` both hold the panel.

## 8. The Android app

**What ships.** A Gradle project in `android-app/`, application id `com.medmaster.app`, minSdk 24,
targetSdk 34, built and signed by GitHub Actions and served at
`https://mye-med.pages.dev/apk/mye-med-android-<version>.apk`.

It is a WebView app with a local server: `MainActivity` serves the bundled tree from
`http://127.0.0.1:<port>` so the page can use `fetch`, absolute paths and storage as it does online.
`ContentUpdater` reads `version.json` and, when `contentZip` names a newer archive, downloads and
unpacks it into `filesDir/content`. `ApkUpdater` compares `versionCode`, downloads the newer APK and
hands it to the system installer through `FileProvider` (`REQUEST_INSTALL_PACKAGES`). Back goes
through WebView history first.

**Where its assets come from.** `android-app/tools/make_assets.py` builds
`app/src/main/assets/www` **from the live site**, not from the `site/` tree in this repo. It inlines
the page and CSS, writes the JSON payloads next to the page instead of inlining them (an 19 MB
object literal in one script block ran V8 out of memory before first paint), and refuses to build on
a base APK whose sha256 does not match `apkSha256` in `version.json`.

**Boundary.** No database binding. Account calls go to the auth worker over HTTPS. Content comes
from `/packs/` and `/data/` or from the bundled copy.

**Build and version.** `.github/workflows/android.yml` runs on a push that touches `android-app/**`
or on `workflow_dispatch` with `version_code` / `version_name`, reads the live `version.json` when
they are empty, signs with `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`, and
uploads the APK as an artifact plus a draft release. A committed `.github/android-version.json` lets
a push carry a store version.

**How a change is verified.** `docs/ANDROID-RELEASE-CHECKLIST.md` before any build (the bundled page
and `SPARTM` must be regenerated, not inherited), `android-app/ci/dex-gate.sh`, the result recorded
in `android-app/ci/last-run.json`, and the manifest check: `tools/deploy/sign_manifest.sh` refuses to
sign with a key whose SPKI is not the pinned `27df86af...6159`, and `scripts/verify-release.mjs`
checks the live site the way the app does, against the key compiled into the client.

**Two other Android trees exist.** `android/build.py` plus a prebuilt wrapper APK is the older lane
(no Gradle, content replaced inside a prebuilt shell). `mye-svg/mye-med-media` holds
`android-native/`, a Java-activity build with Style C colours, defaulting to `9.0.84` / `103` in its
`build.gradle`; it is not the shipped lane.

## 9. The Windows app

**What it is.** A thin Electron shell that loads `https://mye-med.pages.dev`. It holds no content
and no data: what a user sees is the site, one reload behind.

**Update path.** It reads `version.json`, compares `winver` with its own version, downloads
`version.json.exe` through the `/exe/` proxy inside the main process, verifies size and md5 against
`winsize` and `winmd5`, writes a `.cmd` that waits for exit, swaps the exe and restarts it. The
electron-updater feed is a generic feed at `/exe` because the GitHub repo is private and the app can
never read a private release URL directly.

**Builds.** `.github/workflows/win-build.yml` runs on a push to branch `build` or on
`workflow_dispatch`. The panel's build button writes `desktop/ci/build-request.json` on that branch,
which is why the panel needs no Actions permission: a contents-write token can make the commit, and
the push starts the run. The workflow builds the MSIX and the NSIS exe from the real shipped shell in `desktop/` (it pins
Electron 45.5.0) and commits its result, sizes, sha256 and check logs, to `desktop/ci/last-run.json`
so the panel can show it without Actions read permission.

**Distribution.** Releases and the installer in public `mye-svg/mye-med-installers`; Microsoft Store
listing MYE_N, product id `9NZ0WL44LXWS`. The exe is unsigned, so SmartScreen warns.

**How a change is verified.** `desktop/ci/last-run.json` after a build, `scripts/verify-release.mjs`
for the manifest, and the panel's Windows health check.

## 10. Versions, and why one number covers three surfaces

`version.json` on the site is the only place a version is written. `versionCode` and `versionName`
feed the Android build, `winver` and the exe fields feed Windows, and `content` is a separate stamp
that moves on content deploys without changing the app version. Site, Android and Windows share one
number; the Windows update notice shows on Windows only.

A release is not published until `version.json` names it. `publish_apk.sh` deliberately does not
touch `version.json`: the manifest is signed where the key lives, and no phone moves until the
manifest names the build.

## 11. Content and packs

**Shape.** One zip per part, served at `/packs/<subj>-ch<c>-p<p>.zip`, plus a content index. Large
media (audio, video, models) sits in GitHub Releases of private `mye-svg/mye-med` and is streamed
through the Functions in section 3, under tags `content-v1`, `stories-v1`, `sakina-v1`,
`prophets-v1`, `lesson-videos-*`, `atlas-data-v1`. `content-v1` and `prophets-v1` hold content the
app downloads and must not be deleted.

**Catalogs.** `site/packs/index/*.json` are catalogs of what is published. Every number in them must
be measured from the file it names, and `.github/workflows/index-check.yml` enforces that on any
branch that touches them: it downloads the files the index names (`tools/index/fetch_refs.py`) and
checks each number (`tools/index/check_index.py`). `publish.sh` runs the same check and refuses the
deploy.

**Standard.** `data/content-standard.json` is generated by `tools/perf/build_standard.py` from
measurements of every pack, with the owner's thresholds in `data/content-standard.config.json`.
`docs/CONTENT-STANDARD.md` defines the three buckets (READY, TOP UP, REBUILD), says a part with no
usable measurement is NOT MEASURED and is never counted as READY, and requires measuring from the
live site before planning work on a part.

**Merging.** Add-only. An existing key is never touched, and a reused id gets renumbered. Drama
manifests: a new series enters at `series[0]`, `version` goes up by one, and `bytes`, `md5` and
`duration` are read from the file itself.

**Boundary.** Packs are static files. No Function rewrites them. Paid packs live only under
`/paid-packs/` (section 3).

## 12. Where a deploy comes from

**The site.** Six steps, in this order. Step 6 refuses to run without step 5's verdict:

1. `tools/rebuild_deploy_dir.py /tmp/prodD` rebuilds a full mirror of the current production
   deployment from the Pages API (`GET /accounts/<account>/pages/projects/mye-med/deployments/<id>/files`).
   Without this, a deploy deletes whatever the local tree is missing.
2. `tools/deploy/overlay_shell.sh <mirror>` copies the repo's production shell (section 13) over the
   mirror and then asserts that what landed is byte-for-byte the repo's copy. A file that fails to
   land stops the pipeline here. A shell path the repo no longer carries is removed from the mirror
   and named, so the deletion gate in step 6 sees it. This runs inside both `preview.sh` and
   `publish.sh`, so there is no manual copy step left to forget.
3. `tools/deploy/stage_tree.sh` copies the mirror and breaks hardlinks, so an edit lands in one tree.
   (A shared hardlink once shipped rows that were never meant to go out.)
4. `tools/deploy/preview.sh` deploys the tree to branch `gate` and prints the preview URL. Production
   is untouched.
5. `tools/deploy/gate_run.sh <preview-url>` runs the gate and writes a verdict file bound to the
   content fingerprint. One automatic retry is allowed, and only for a cold-load console flake.
6. `tools/deploy/publish.sh deploy` overlays the shell again, checks the verdict and the fingerprint,
   runs the credit audit, the manifest hash check, the index guard, the part gate and the deletion
   gate, then `wrangler pages deploy . --project-name mye-med --branch main --commit-dirty=true` from
   inside the deploy directory.

The last production deployment at the time of writing was `2026-12-14T05:54Z`. The Pages projects
have no Git integration (`source` is empty on every one of them), so a push to this repository does
not deploy anything.

### The pipeline has a hole in its history

`publish.sh` has not been able to complete since `2026-12-12T23:55:14Z`, commit `9cbac538b1`
("publish: refuse the deploy when packs/index/*.json (status: published) does not match the files it
names"). That commit's entire diff is `tools/deploy/publish.sh`, +29/-2, and in that one edit it
started calling three helpers: `credit_audit.py`, `verify_manifest_hashes.py` and `fpr.sh`. None of
the three existed in this repository, on any branch, in any commit. Checked on 2026-12-14: zero
commits ever touched either gate script, no path on `main`, `android-manifest-sig` or `build`
contains them, and `fpr.sh` has exactly one commit, the one that added it.

- From that commit until `2026-12-14T06:56Z` the fingerprint guard compared the gate's real md5
  against an empty string, because `fpr.sh` did not exist, and refused at exit 12.
- With `fpr.sh` written (`e769f4129b`) the chain gets one gate further and refuses at exit 14, on a
  credit audit that has never existed. `verify_manifest_hashes.py` would stop it at exit 1 next.

So nothing has gone through `publish.sh` to production since 12 December. Every deploy that reached
the site in that window went around the pipeline: **279 production deployments** between
`2026-12-12T23:56:21Z` and `2026-12-14T05:54:06Z`, every one an `ad_hoc` upload on branch `main` (3
on 12 December after the break, 244 on 13 December, 32 on 14 December; busiest hour 27 deploys). The
first landed 67 seconds after the commit that broke the script. `tools/gen_publish.sh` calls
`wrangler pages deploy` directly with no gate, and the preview branches in the same window (`gate`,
`preview-gate`, `preview-dlgate`, `fntest`, `pingtest`) include names no script in this repo
produces, so some of those were run by hand.

The gates were not wrong. They were never on the path. A statement that "the gate passed" for a
deploy in that window describes nothing, and the content that reached users in it was never checked
by anything in `tools/gate` or `tools/deploy`.

**Both of those gates now exist.** `publish.sh` has called `tools/deploy/credit_audit.py` and
`tools/deploy/verify_manifest_hashes.py` since 12 December; neither had ever been written. They are
written now, each with a test that fails when its rule is broken
(`tools/deploy/test_credit_audit.py`, `tools/deploy/test_verify_manifest_hashes.py`).

- `credit_audit.py` audits `practical/data.json`: every image under CC BY or CC BY-SA must name its
author, which is the line the app renders under the image. It prints how many images it examined and
refuses to pass when that count is zero. Against the live data on 2026-12-14: 17,017 images examined,
5,459 under CC BY or CC BY-SA, all 5,459 credited, 53 with no licence value (counted, not failed).
- `verify_manifest_hashes.py` verifies the release signing material: `version.json` parses and carries
the fields `docs/RELEASE-KEYS.md` names, `version.json.pub` and `version.json.rsa.pub` match their
pinned SPKI fingerprints, and both signatures verify over the exact `version.json` bytes. A bad
Ed25519 signature stops the deploy (exit 1). A bad RSA signature warns and does not block, because
`docs/RELEASE-RESIGN.md` records that pair as inconsistent and the app never reads it.

Its name overstates it, so be exact about the scope: it checks the **signing material**, not the
contents of the deploy. It does not download the exe or the apk and compare them to `winSha256` /
`apkSha256` (that is `scripts/verify-release.mjs`, run against the published site), and no manifest in
the tree records a hash per file. "The manifest's hashes match the files" is a rule that does not
exist yet; it has to be written before it can be checked, and nothing here covers it.

### Dry run against production, 2026-12-14

Run in check mode against a mirror rebuilt from production deployment `345d3c77` (2026-12-14T05:54Z,
16,252 files). Nothing was deployed. Every gate was run in `publish.sh` order, so this is what a real
publish would meet today.

| Gate | Verdict | What it measured |
| --- | --- | --- |
| shell overlay | pass, 27 files unchanged | the repo's shell against live: identical |
| fingerprint + verdict | pass | the tree against the gate verdict's fingerprint |
| `credit_audit.py` | pass: 17,017 images examined, 5,459 under CC BY or CC BY-SA, all credited, 53 with no licence value | the product: `practical/data.json` against the credit rule |
| `verify_manifest_hashes.py` | pass: 11 fields, 2 keys, 2 signatures | the release signing material |
| index guard | **blocks, exit 15**: `packs/index/anat.json`, 449 problems in 403 rows | the product. One row checked by hand: `/dl/anat-ch1-p2-L1.pdf` is byte-identical to live and measures 44 pages / 13,462 words, while the index claims 23 / 10,122. The index's own `generated_by` says it was restored from `anat.json.bak (12 Dec 21:50)` on 2026-12-13, so it predates the files it describes. Every other index in the tree is `status: debt`, which `publish.sh` lists and does not enforce |
| lessons guard | **blocks**: 32 problems in 180 rows | mixed. 31 rows name `/dl/msk-*.pdf`, and that path answers **401** to anything outside the paid gate while `/dl/anat-*` and `/dl/phys-*` answer 200, so those 31 are a download the pipeline cannot make, not a lesson students cannot open. The 32nd is real: `count says 177, the file has 180 rows` |
| part gate | pass, 23 parts, 18 whole, 5 warned, 0 blocked | the product |
| deletion gate, no manifest | pass, `deletion check skipped` | nothing. With no recorded manifest it exits 0 silently, which is the same fault as a credit audit passing over zero images |
| deletion gate, manifest from the live deployment | **blocks**, naming 257 files | adjacent. All 257 are the paths the rebuild could not download: 92 `/paid-packs`, 53 `/dl`, 45 `/usb`, 22 `/packs`, 8 `/preview`, 5 atlas, 3 `/practical` (116 pdf, 113 html, 22 zip, 5 jpg). It cannot tell "could not download" from "would delete", and it has no way to ask |

Two things this dry run established about the pipeline itself:

- **`tools/rebuild_deploy_dir.py` takes the newest deployment of any environment.** At the time of the
  run the newest was a preview (`errors-preview`, 2026-12-14T07:04Z), so the documented rebuild step
  would have built the mirror from a preview branch. The dry run pinned `environment: production`
  instead. The script needs that filter before anyone trusts a mirror built by it.
- **Three of the gates cannot separate "the pipeline could not fetch it" from "it is not there".**
  The lessons guard and the deletion gate both report a 401 as absence, and the deletion gate also
  passes silently when it has no manifest to compare. Those are defects in the checks, not in the
  content, and they are why a publish stops today for reasons that are not the deploy's fault.

### Second dry run, after the four fixes, 2026-12-14

Same procedure, clean mirror built by `tools/rebuild_deploy_dir.py` itself from production deployment
`869e2500` (2026-12-14T08:20:25Z, 16,252 files). The rebuild wrote its own fetch-failure list, so every
gate read the same record the mirror was built from. `publish.sh check` **exits 0**, and the statement
after that exit is the deploy wrapper: on a clean mirror the pipeline reaches the deploy step.

| Gate | Verdict | What it measured |
| --- | --- | --- |
| shell overlay | pass, 27 files, 0 changed | the repo's shell against live |
| fingerprint + verdict | pass | the tree against a **stub** verdict (`pass: true`, fingerprint taken after the overlay). The browser gate itself was not exercised; that part of this run is adjacent to the product |
| `credit_audit.py` | pass: 17,017 images, 5,448 under CC BY or CC BY-SA, all credited, 53 with no licence value | the product. 161 carry a credit line with no link to the material; reported, not blocking |
| `verify_manifest_hashes.py` | pass: 11 fields, 2 keys, 2 signatures | the release signing material, not the deploy |
| index guard | pass: `packs/index/anat.json`, 403 rows, 403 measured, 357 of them out of a part's pack zip | the product |
| lessons guard | pass: 180 rows, 149 measured, 31 could not be fetched (all `/dl/msk`, http-401), 0 problems | the product |
| part gate | pass: 23 parts, 18 whole, 5 warned, 0 blocked | the product, partly adjacent: a stale catalogue warns |
| deletion gate | pass: 16,252 live, 16,005 in tree, 9 new, 256 could not be fetched, 0 would be deleted | the product. The 9 new files are site config the rebuild copies from the repo (`functions/`, `_headers`, `_routes.json`, `_redirects`), absent from Cloudflare's file list by design |

What the four fixes changed, and what each one was hiding:

1. `rebuild_deploy_dir.py` pins `environment: production` and refuses when there is none. A preview
   could otherwise supply the file list a production deploy was built from.
2. The deletion gate has a third answer. `COULD NOT FETCH` is separate from `MISSING FROM TREE`, the
   rebuild records that list at `<mirror>.fetch-failures.json`, and a missing manifest exits 4 instead
   of passing over nothing. Live paths carry a leading slash and a tree walk does not, so both sides
   are normalised: before that, all 16,252 files read as both new and deleted at once.
3. `check_lessons.py` reports the 31 `/dl/msk` rows as paths the pipeline could not fetch.
   `--write-count` fixes the count a catalogue states about itself from the rows present.
4. `check_index.py` resolves a row in the tree **or** inside the part's own pack zip. 357 of the 403
   anatomy rows name zip members (`Lessons/Anatomy_Ch2_Part2_L01_EN.pdf` inside
   `packs/anat-ch2-p2.zip`), so the guard called them missing and refused to write. With that fixed,
   `--write` regenerated the index from the files: 403 rows measured, 180 changed, 372 `words_ar`
   values dropped because no row names an Arabic file behind them.

Two content defects the run found, both live, neither fixed here because both are app content:

- `lessons.json` declares `count: 177` over 180 rows. It says that on the site, not only in the mirror.
- The anatomy index's word counts were wrong by up to 2.5x: `ch1 p2 L1` said 10,122 words / 23 pages
  where the file measures 13,462 / 44, and `ch2 p2 L1` said 3,783 where the file says 9,614. The page
  counts were right. The regenerated `anat.json` exists only in the dry-run mirror.

95 other indexes still carry numbers nobody can verify. `publish.sh` prints them as `INDEX DEBT` and
does not enforce them.

### What a request costs

`_routes.json` routes everything under `include: ["/*"]` to the Functions runtime except the prefixes it
excludes: packs, practical, dis, ospe, rad, qp, atlas, atlas3d, data, vendor, fonts, js, drama, usb,
icons, bgr. Of the 16,252 live paths, 14,991 fall under an excluded prefix and are served as static
assets; 1,261 do not, and go through the Functions runtime: `vh` 378, `dl` 299, `pdf5` 187, `notes` 144,
`paid-packs` 92, root 55, `css` 24 and smaller sets.

Two consequences. Every paid lesson download is under `/dl/`, which is **not** excluded, so each one is
a Function invocation. And a full rebuild of the site, which fetches all 16,252 paths, spends about
1,261 Function requests even though 92 percent of it is static.

**The Android APK.** Build through the workflow, then `tools/deploy/publish_apk.sh <version> <apk>
<sha256> --yes`: a **non-draft** release `v<version>` holding an asset named
`mye-med-android-<version>.apk`. Then sign the manifest with `tools/deploy/sign_manifest.sh` where
the key lives.

**The Windows app.** Build through the panel's button or `workflow_dispatch`, upload the exe and MSIX
to `mye-svg/mye-med-installers`, point `version.json` at them (`exe`, `winsize`, `winmd5`, bump
`content`), then deploy the site.

## 13. The production shell is in this repo

Until today the shell that production serves existed only on the live site. The repo held
`site/index.html`, a 10.6 MB single-file build that the site does not serve, while the page students
load was a 661 KB shell that pulled `/css/`, `/js/` and `/vendor/` files no repository contained.
Every check that compared the repo to production was therefore measuring something other than what
students load.

The shell is now committed at the paths the site serves it from, so the repo root mirrors the
production URL space:

| Served path | In the repo |
| --- | --- |
| `/` (and `/index.html`, which 308s to `/`) | `index.html` |
| `/css/app-66770de752.css`, `/css/stylec2.css` | `css/` |
| `/js/app.js`, `/js/app-7d37b1e974.js`, `/js/exampanel.js`, `/js/vplay.js`, `/js/rchips.js`, `/js/qwhy.js`, `/js/trial.js`, `/js/map-panel.js`, `/js/player-ui.js`, `/js/notes-map.js`, `/js/lesson-map.js` | `js/` |
| `/vendor/noto-emoji.woff2`, `/vendor/plexar-400/500/700.woff2`, `/vendor/plexlat-400/500/700.woff2` | `vendor/` |
| `/drama/drama.css` | `drama/drama.css` |
| `/sw.js`, `/site.webmanifest`, `/favicon-16.png`, `/favicon-32.png`, `/icon-192.png` | same names at the root |

Two rules:

- These files are byte-identical to production. They are the source for the shell now, not a mirror
  to tidy: do not reformat, rename, minify or reorganise them.
- `site/index.html` is still the old single-file build, and production does not serve it. Both stay
  until someone decides which one wins. Do not delete either, and do not "fix" one to match the
  other.

Not included on purpose: `/data/*` payloads (including `/data/spdfn.js`, which the shell loads as a
script), `/packs/`, and the rest of the generated content. Those are build artefacts and the deploy
mirror carries them.

**The drift check.** `tools/deploy/check_shell_drift.py` reads `tools/deploy/live-shell.sha256`, one
`sha256  <served path>` line per file, fetches each path from `https://mye-med.pages.dev`, and fails
if the live bytes, the manifest and the repo file disagree.

    tools/deploy/check_shell_drift.py             # exit 0 = the repo copy is what students load
    tools/deploy/check_shell_drift.py --write     # refresh the copy and the manifest from live

Run it before starting work on a screen. A failure means the repo copy is behind production, and
anything built on it is built on last week's shell. After a deploy that changed the shell, run
`--write` and commit the result. Using `--write` to clear a failure without a deploy is how the hole
reopens.

**It is in the pipeline.** `preview.sh` and `publish.sh` both call `tools/deploy/overlay_shell.sh`
before anything is built or checked, so the order is rebuild from live, overlay the repo shell,
preview, gate, publish. After the overlay the mirror's shell is the repo's shell by construction,
and the overlay asserts that each copied file landed byte-for-byte; a copy that does not land stops
the pipeline instead of shipping the live shell. A shell path the repo no longer carries is deleted
from the mirror and named in the output, which is what the deletion gate in `publish.sh` reads.

The two checks do different jobs and neither replaces the other. The drift check compares the repo to
live and is for the start of work, and after a deploy that changed the shell. The overlay makes the
mirror match the repo and is for the pipeline.

## 13b. Four instrument errors, one shape

On 2026-12-14 four different lanes, each confident, each measuring the wrong thing and reporting it as
the thing itself. None of the four was a mistake in the code being checked. Each was a mistake in what
the check was looking at, and each would have passed for a clean result.

1. **A base URL prepended to a path that was already absolute.** A sweep joined `https://mye-med.pages.dev`
   with `/dl/...` paths and got 22 404s for files that were serving fine. It measured the URL builder's
   output and reported it as the site's file set.
2. **The serving route confused with the storage route.** A lane asked `/pf/<subject>/ch<N>/p<N>/merged_EN.pdf`
   when the question was whether the part existed in storage, and reported 36 parts missing that were
   served and open. The serving route answers 401 or 404 for reasons that have nothing to do with
   whether the file is there.
3. **A zero word count read as empty content.** 682 parts carry no lesson-level word count at all,
   and every one of them serves a merged PDF of real text. The lane read a field nobody had filled as
   a measurement of nothing, and was one step from deleting 61 verified numbers. The two facts have to
   be said together: 682 parts had no lesson-level word count, while every one of them serves a merged
   PDF.
4. **The newest deployment of any environment.** `rebuild_deploy_dir.py` took `deps[0]`, the newest
   deployment of any kind. At the time the newest was a preview branch, so the documented rebuild step
   could have built a production deploy out of preview content. "Newest" was measured and "production"
   was assumed.

A fifth, caught before it shipped, belongs to the same family: a dry run subtracted "paths the rebuild
could not fetch" from the live file list and reported "0 would be deleted". That measures intent, not
consequence. A Pages deploy replaces the whole file set, so the 247 paid paths it could not fetch would
have been removed by a deploy that every gate called clean.

**The shape.** Every one of these reported the absence of evidence as evidence of absence. A check that
cannot see something and a check that has seen nothing wrong produce the same empty result, and only
one of them is a pass.

Before trusting any count, ask two questions: what did it count, and can that thing be absent for a
reason other than absence? If the answer to the second is yes, the count needs a third bucket, not a
smaller number. That is why the deletion gate, the lessons guard and the content-index gate each carry
"could not fetch" or "unverified" next to "missing", and why the counts are printed separately.

## 13c. A pack build that writes two files per lesson

Measured on 2026-12-14, and it will happen again on the next build of the two subjects named here
unless the builder is changed.

`pall` and `cvs` packs contain two files for the same lesson. In `pall ch2 p3` lesson 1 exists as
`Lessons/L01_Constipation_Diarrhoea_and_Bowel_Obstruction_EN.pdf` (23,297 bytes) and as
`Lessons/L1_EN.pdf` (73,247 bytes). In `cvs ch1 p1` lesson 1 exists as two truncated names of different
lengths, 79,478 bytes and 37,608 bytes. Every pall part carries exactly one such pair, always lesson 1;
cvs carries twenty across five parts.

The index then has a row for each file, so a part that holds 10 lessons shows 11 entries and a student
sees the same lesson twice. That is the defect behind 44 of the 61 duplicate rows measured that day.

The two files are not the same lesson twice: their text shares about 38 percent of its vocabulary in
pall and 41 percent in cvs. They are two editions, and which one is the lesson is a content decision,
not an index one. The index keeps the pack-member row and records the other in
`tools/index/duplicate-rows-result.json` as an orphan with both sizes, page counts and first
paragraphs.

**What the builder must do.** Write one file per lesson and retire the other, so the index and the pack
agree by construction. Until it does, every rebuild of pall or cvs re-creates the pair, and the index
is right for a week and wrong after. A separate case lives in `phys ch2 p3`: the served
`/dl/phys-ch2-p3-L1.pdf` is 26 pages and the pack member 20, sharing 99 percent of their words, so
the pack holds a shorter edition of a lesson the site serves in full.

## 13d. A manifest key is not a title

The fifth instance of one shape in a single day. A rebuild wrote 207 lesson rows with the title taken
from the pack manifest's key, and the key is the string `lessons`. So in 207 parts across 20 subjects a
student has been reading a lesson whose title is the word "lessons". All 207 were lesson 1, one per
part, which is the signature of a build reading the first entry of a manifest structure rather than the
lesson it describes.

**The rule for every index builder.** A row's title comes from the lesson: the largest text on page 1
of the file the row names. Not from the manifest, not from another index, not from a file name. A build
that cannot find a lesson's title must fail on that row rather than write whatever the manifest key
happens to hold. A field that is a key in one context and a title in another is exactly how this
happens, and the failure is invisible in every count: the row is present, the file is right, only the
words a student reads are wrong.

The 207 replacements, each with the file that was read and the heading taken from it, are in
`tools/index/retitled-lessons.json`.

## 13e. A pattern list written relative to the wrong root

`tools/deploy/check_docs_gate.py` exists to fail a push that changes how the app behaves without
touching this document or `DESIGN-SYSTEM.md`. It shipped with a `SOURCE` list of `"js/"`,
`"css/"`, `"index.html"`, `"sw.js"`, `"functions/"` - paths as they look from inside the site
tree. Git reports paths from the repository root, where the same files are `site/js/`,
`site/css/`, `site/index.html`, `site/sw.js`, `site/functions/`. Not one pattern matched, so the
gate guarded `tools/deploy/` and `tools/index/` and was blind to the app itself.

The fix is the two-line change that adds the `site/`-prefixed patterns. The proof is the point:
a scratch commit touching `site/js/app.js` with no document change went from exit 0 to exit 1
after the fix, and the same change with `Docs-Reviewed: ARCHITECTURE DESIGN-SYSTEM` in the
message still exited 0.

Two rules fall out of it, and they are the same rule at two layers:
- A check that names paths must be proved against the real tree, not reasoned about from the
  file that defines the patterns. Construct the case that should fail and watch it fail.
- When a check passes, ask what it examined. The gate was green for a day because it examined
  nothing it was meant to examine.

A smaller fragility, recorded rather than fixed: the range mode compares commit *seconds*, so a
source commit and a document commit landing in the same second compare as equal and pass.

## 14. Not documented, do not invent

These are real gaps. Each one was checked before it was written here, and none of them has an answer
in the repository or in the live system.

1. **The auth worker's source and the D1 schema.** Neither is in a repository. The bindings and the
   endpoints in section 5 were read from the live worker and from its callers.
2. **The `mye-deploy-probe` and `mye-drug-reports` workers.** They exist in the account. No source,
   no documentation, purpose unknown.
3. **The Pages projects `mye-med-plates` and `mye-med-assets`.** They exist. No source in any repo,
   purpose unknown.
4. **Which panel copy deploys.** `panel/` here and `panel-src/` in `mye-svg/mye-med-media` both hold
   it, and neither says which one is uploaded to `mye-ctl-02372ecdc6cf`.
5. **Whatever serves `/pf/`.** Every part PDF is fetched through `/pf/<subject>/ch<N>/p<N>/merged_EN.pdf`.
   On 2026-12-14 that route answered 200 for 1,989 parts. Its source is
   `functions/pf/[[path]].js` (22,228 bytes) on the `build` and `paywall-source` branches and in the
   deploy tree; it is absent from `origin/main`, whose `site/functions` holds only seven files, and
   that absence is what made it look missing from here. It is not in `_routes.json`'s exclude list,
   which means every one of those requests runs through the Functions runtime.
6. **The `mye-med-media` repository's role.** It holds `android-native/`, `winapp/`, `panel-src/`,
   `media/`, `config/audit` and `scripts/`. It is private and its contents are not described
   anywhere; treat it as source of truth only for the trees named in sections 7 to 9.
