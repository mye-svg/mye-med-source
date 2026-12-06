# أدوات النشر والدمج

- `merge_practical.py <zip> [--apply]` — دمج باك صور العملي في `practical/data.json` (add-only):
  يقرأ `items.json` من الزيب، يحدد المفتاح من اسم الزيب (`subj-cN-pM` → `subj/N/M`)،
  يتأكد إن مفيش id مستخدم قبل كده (ولو فيه يعمل renumber لنفس الفصل ويعيد تسمية الصورة)،
  ينسخ الصور لمجلد `practical/img`، ويكتب `data.json` بنفس صيغة الموقع (compact).
  بدون `--apply` بيبقى dry-run بيطبع اللي هيتضاف.

## خطوات النشر
راجع `DEPLOY.md` في جذر الريبو.
