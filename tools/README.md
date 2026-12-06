# أدوات النشر والدمج

- `merge_practical.py <zip> [--apply]` — دمج باك صور العملي في `practical/data.json` (add-only):
  يقرأ `items.json` من الزيب، يحدد المفتاح من اسم الزيب (`subj-cN-pM` → `subj/N/M`)،
  يتأكد إن مفيش id مستخدم قبل كده (ولو فيه يعمل renumber لنفس الفصل ويعيد تسمية الصورة)،
  ينسخ الصور لمجلد `practical/img`، ويكتب `data.json` بنفس صيغة الموقع (compact).
  بدون `--apply` بيبقى dry-run بيطبع اللي هيتضاف.

## خطوات النشر
راجع `DEPLOY.md` في جذر الريبو.

- `rebuild_anat_pack.py <old.zip> <expanded_dir> <content-index.json> <pack_key> <out.zip> [--apply]` —
  يستبدل جوه باك الأناتومي ملفات EN في مكانها (merged_EN · 1_Explanation_EN · Lessons/*_EN · manifest.json)
  ويسيب AR والـfigures والـBank والكويزات زي ما هم، ويحدّث `pages` في content-index من عدد صفحات merged.
- `upload_release_asset.py <file> <asset_name> --tag <tag>` — يرفع أصل على ريلز الريبو الخاص،
  ولو الاسم موجود بيطبع EXISTS ويسيب كل حاجة (إضافات فقط). التوكن من `$GITHUB_TOKEN_FILE`.
