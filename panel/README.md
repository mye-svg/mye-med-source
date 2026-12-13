# MYE MED — لوحة التحكم (المصدر)

مشروع Pages: `mye-ctl-02372ecdc6cf` — اللوحة على `https://mye-ctl-02372ecdc6cf.pages.dev`.

`_worker.js` هو البандل المنشور، وهو المصدر اليدوي هنا (الـ`api/*.js` الأصلية بتتبني جواه).
`functions/_middleware.js` هو بوابة الهيدرز الأمنية + CSRF، و`tools/assert-headers.mjs` بيفحصها.

## النشر

```bash
npm run gate          # بوابة الهيدرز: لازم تعدّي قبل أي نشر
npx wrangler pages deploy . --project-name=mye-ctl-02372ecdc6cf --branch main --commit-dirty=true
```

`npm run deploy` بيعمل الاتنين، بس بيتطلب `wrangler` على الـPATH.
لينك معاينة (مش الحي): غيّر `--branch` لاسم تاني، والرابط يبقى `<branch>.mye-ctl-02372ecdc6cf.pages.dev`.

الرجوع: انشر شجرة من كوميت قديم (`git archive <sha> | tar -x -C /tmp/rollback`) — مش تصلّح على الحي.

## متغيّرات البيئة المطلوبة (أسماء بس — القيم في لوحة Cloudflare)

`CF_PAGES_TOKEN` · `CF_LOGS_TOKEN` · `GH_MEDIA_TOKEN` · `GH_ACT_TOKEN` · `GH_REL_TOKEN` · `AUDIT_PROXY_KEY` · `REPORTS_KEY` · `CODEMAIL_KEY` · `PANEL_INTERNAL`

## ربط KV (في `wrangler.toml`)

`ERRKV` (بلاغات) · `QREPKV` (بلاغات الأسئلة) · `PAIDKV` (طابور النشر وأجزاء مدفوعة — نفس namespace الموقع)

## مسارات الـAPI

`/api/login` · `/api/cfg` · `/api/errrep` · `/api/errreps` · `/api/qreps` · `/api/partpaid` · `/api/:path*` (بروكسي)

`/api/partpaid`: `GET` بيرجّع الأجزاء اللي نيّتها مدفوعة، `POST {key, paid, pass}` بيقلب جزء واحد.
محتاج جلسة أدمن + كلمة السر مع كل قلب، وبيسجّل النية بس — «مدفوع» ما بتتكتبش من هنا.
