# نشر MYE_MED على Cloudflare Pages

## المكوّنات
- Pages project: `mye-med` (account `bb4e7184eb527fd010fdcb596f4d23ff`)
- Production branch: `main` → `mye-med.pages.dev`
- Auth worker: `mye-med-auth` · Pay bot: `medmaster-bot` · Panel: `mye-ctl-02372ecdc6cf.pages.dev`
- ريلز الملفات: repo خاص `mye-svg/mye-med` (tags: `stories-v1`, `sakina-v1`, `lesson-videos-drama-v1`, `prophets-v1`, ...)

## مجلد النشر
`site/` هو جذر النشر. Pages Functions في `site/functions/`:
- `functions/gha.js` → `/gha` (بروكسي صوت الريلز، يقرأ التوكن من `GH_MEDIA_TOKEN` أو `GH_MED_TOKEN`، يحتاج توكن عنده صلاحية على الريبو الخاص)
- `functions/pv.js` → `/pv` (بروكسي فيديو `prophets-v1`)
- `functions/media/manifest.js` → `/media/manifest`
- `_headers` و `_routes.json` لازم يكونوا في نفس الجذر.

## خطوات النشر من الصفر
1. `git clone https://github.com/mye-svg/mye-med-source` (يحتاج توكن).
2. هات مجلد المحتوى (الصور/الملفات الصوتية/الباكات) من مصدره، أو استرجع مانيفست اللايف:
   `GET /accounts/<A>/pages/projects/mye-med/deployments/<id>` → `result.files` (path → hash) ثم نزّل كل مسار من `https://mye-med.pages.dev<path>`.
3. `cd site && CLOUDFLARE_API_TOKEN=... npx wrangler@4 pages deploy . --project-name mye-med --branch main --commit-dirty=true`
   - لازم تشغّل الأمر من داخل مجلد النشر نفسه، وإلا wrangler مش هيلقط `functions/`.
4. تحقق بعد النشر: `/gha?t=lesson-videos-drama-v1&f=<name>.mp3` (200 + Range 206 + 401 لتاج غلط)، `/pv?f=x.mp4` (404 "Not found")، `/media/manifest` (`{"items":[]}`)، `/version.json` (no-store)، والملفات الثابتة بالهاش.

## إعدادات المشروع (secrets)
`AUDIT_KEY_HASH`, `AUDIT_PROXY_KEY`, `CT_SECRET`, `GH_MEDIA_TOKEN`, `GH_MED_TOKEN` — التوكن الشغال على الريبو الخاص هو اللي دالة `/gha` بتستخدمه؛ لو الأول فشل بتنتقل للتاني.

## ملاحظات
- الدمج دائمًا add-only: مفتاح موجود مايتلمسش، وأي id مستخدم بيتعمل له renumber.
- مانيفست الدراما: مسلسل جديد بييجي `comingSoon:true` و`episodes:[]` → شيل comingSoon، ضيف الحلقة برقمها، رتّب بالأرقام، و`bytes`/`md5`/`duration` تتقري من الملف نفسه.
- ترتيب مسلسلات الدراما: المسلسل الجديد بيتحط **في أول المصفوفة** (`series[0]`) قبل النشر، مش في مكانه الأبجدي. السبب: الترتيب في `drama.js` ثابت — اللي عليه `comingSoon` أو من غير حلقات بينزل آخر القايمة، والباقي بترتيب المصفوفة زي ما هو، فمفيش أي فرز بالتاريخ في الكود. القاعدة اللي طالبها: الأحدث فوق. بعد النقل زوّد `version` بواحد، واتأكد إن باقي المسلسلات بنفس ترتيبها ومفيش حلقات ناقصة أو زيادة.
- ملفات المانيفست: `/drama/manifest.json` · `/packs/video-links.json` · `/packs/content-index.json` · `/practical/data.json` · `/practical/catalog.json` · `/data/study-notes.json`.

## /exe/latest.yml (Windows in-app updater manifest)

`/exe/latest.yml` is what every installed Windows app reads to find a new build
(`app-update.yml` points the generic provider at `https://mye-med.pages.dev/exe`).
It is a **static file in the site tree** at `site/exe/latest.yml`, and
`/exe/latest.yml` is listed in `_routes.json` `exclude` so the `/exe/[[path]]`
function does not intercept it (that function resolves other files from GitHub
release assets, and only searches the 100 newest releases, so a manifest living
on an older release tag can fall out of its window).

Rules:
- Keep `site/exe/latest.yml` in the tree and keep `/exe/latest.yml` in
  `_routes.json` `exclude`. Removing either drops the manifest and breaks updates.
- When a new Windows build ships, update `version`, `files[0].sha512`,
  `files[0].size`, `path`, top-level `sha512` and `releaseDate` in the same
  commit that uploads the exe, and check the sha512 against the served file:
  `curl -s https://mye-med.pages.dev/exe/<name>.exe | openssl dgst -sha512 -binary | base64 -w0`
- `gate_run.sh` now fails the gate if `/exe/latest.yml` does not return a body
  starting with `version:`, so a deploy cannot silently drop it.
- After every publish confirm: `/exe/latest.yml` 200, the exe 200 with its real
  byte size, and the `.blockmap` 200.
