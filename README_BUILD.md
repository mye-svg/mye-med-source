# MYE MED source bundle

Private source for MYE MED (site, Android app, Windows app, Telegram bot, content tools).
Educational lecture-review drafts, not prescribing protocols; not clinically verified. Non-commercial app.

## Layout
- site/      the web app. index.html is the whole app (single file). data/*.js are lazy chunks. functions/pv.js is the Cloudflare Pages video proxy.
- tools/     content scripts: pharm_add.py, hist_add3.py (add questions to a part's bank), mkhtml.py, mkexam.py (PDF sections), topdf.js (HTML to PDF with headless Chrome via puppeteer), DH.js (health check of the live site), gen_publish.sh (publish a pack, my deploy flow).
- android/   build.py (inlines the site into index-android8.html and repacks the APK), rel.py (GitHub release uploader), notes883.md.
- bot/       worker.js, the live Cloudflare Worker (bundled). Bindings (KV, secrets, tokens) are set in the Cloudflare dashboard, not in the code.
- 3d/        scripts that build the 3D anatomy extension (apply3d.py and helpers). The GLB models are in the release assets.

## Run the site locally
    cd site && python3 -m http.server 8080
Open http://localhost:8080. Content packs are fetched from the public release:
https://github.com/mye-svg/mye-med/releases/tag/content-v1 (asset names like pharm-ch5-p1.zip, plus content-index.json).
The app reads them from the "packs/" path of the site; for a full local copy, download the assets into site/packs/.

## Deploy the site (free)
Cloudflare Pages, project "mye-med": from inside site/ run
    npx wrangler pages deploy . --project-name=mye-med --branch=main
(site/ must be deployed as a whole, including functions/.) Use a branch other than main for a preview.

## Build the Android APK
> The app's drama player comes from the site: `android-app/app/src/main/assets/www/drama/drama.js`
> is a build artifact copied from `https://mye-med.pages.dev/drama/drama.js` by
> `android-app/tools/sync_drama.py` (run first by `android-app/tools/build_android.sh`, which
> stops if the copy on disk still differs from the live file). Never edit that file in place:
> a local edit is overwritten on the next build and a site fix that is not synced ships an old player.

1. Take the base wrapper APK (release asset base-apk, see the release of this repo) and build.py.
2. Edit the paths at the top of build.py, run it: it writes index-android8.html and repacks the APK.
3. Sign with YOUR OWN keystore (apksigner). The original signing key is not included on purpose. An APK signed with a different key will not install over the existing app: uninstall first (this removes local progress).
No Gradle project exists; the wrapper is a prebuilt APK whose web content is replaced.

## Windows app
A thin loader of the live site (https://mye-med.pages.dev). The setup exe is on the public release v8.8.3.

## Telegram bot
bot/worker.js is the bundled live worker (it includes data). Deploy with wrangler or the Cloudflare API to a worker named medmaster-bot, and recreate its bindings and secrets yourself.

## Rules the project follows
Official, licensed or open sources only. No typed Quran, hadith or qira'at text. No NC/ND content except the approved exceptions. Free Cloudflare plan only.

## Secrets
None are in this bundle. Scripts read tokens from local files (a vault path); replace with your own env variables.

## Added files
- MYE-MED-guide-ar.pdf / .md: the full step-by-step guide in Arabic (Windows).
- android/prep.py: patches the wrapper APK (version, page, images). The wrapper APK is the release asset `wrapper-final869.apk` of this repo (release project-assets-v1).
- Scripts now use one work folder: env MYE_WORK (default: <temp>/mye). Run `python tools/setup_work.py` once (see guide section 5.0). bash scripts need Git Bash on Windows; PDF steps need poppler. Not run end-to-end on Windows yet. Tokens: set GH_TOKEN_FILE or env variables.
