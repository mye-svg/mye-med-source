# أسرار بوت `medmaster-bot` — أسماء بس

القيم في لوحة Cloudflare فقط (Workers → medmaster-bot → Settings → Variables and Secrets).
**ممنوع تتكتب هنا أو في أي ملف في الريبو.**

`ADMIN_CODE` · `BOT_TOKEN` · `FCM_SA` · `PANEL_INTERNAL` · `PANEL_SECRET` · `PAYK` · `VAPID_PRIV` · `VAPID_PUB` · `WEBHOOK_SECRET`

## قبل أي نشر

1. سجّل الـversion id الحي: `GET /accounts/<acc>/workers/scripts/medmaster-bot/versions?per_page=1`
2. انشر: `npx wrangler deploy`
3. تحقق فورًا على الحي: `/pay/me` بيرد صح، `/admin/api/*` = ٤٠١ مش ٥٠٠، `/push/*` شغال، `/paid-packs/` = ٤٠١ بدون توكن.
4. أي واحد رجع ٥٠٠ أو اتغيّر → رجوع بالـversion id، ومتصلّحش على الحي.

## سجل النشر

- `1a7472bf-af99-4149-a0f2-c9883fa6291f` (رقم 159) — آخر نسخة قبل مسار النشر، 2026-12-12 17:42 UTC.
- `bde36671-d3b3-4acf-9e77-6bf66995a39b` — نفس الكود بالظبط، بإعداد `wrangler.toml` الجديد. التحقق: ١٣ ربط كلهم موجودين، `/pay/me` ٤٠١، `/admin/api/cfg` ٤٠١، `/push/key` ٢٠٠، `/pay/config` ٢٠٠ بالأسعار 75، `/paid-packs/` ٤٠١.
- `bff2b6ab-a4b8-4ed7-aa39-941d4eed5a73` — إضافة `/trial/*` (التجربة). نفس الأربعة عدّوا + `/trial/me` ٤٠١ من غير جلسة.
