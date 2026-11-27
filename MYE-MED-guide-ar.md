# دليل MYE MED الكامل: إزاي تشتغل على التطبيق بنفسك (ويندوز، خطوة بخطوة)

> الدليل ده مكتوب لمبتدئ. كل أمر منسوخ جاهز للصق في PowerShell. مفيش أي كلمة سر أو توكن هنا، بس أسماء وأماكن الحصول عليهم. أي حاجة مش متأكد منها هتلاقيها مكتوبة صراحة "غير مجرّب".
> تنبيه طبي ثابت: المحتوى مسودات مراجعة محاضرات تعليمية، مش بروتوكولات علاج، وغير موثّق إكلينيكيًا.

## 0. الصورة الكبيرة (اقرأها الأول)

التطبيق من 5 حتت:

| الحتة | فين | بتتحدّث إزاي |
|---|---|---|
| الموقع | Cloudflare Pages، مشروع اسمه mye-med، العنوان https://mye-med.pages.dev | نرفع فولدر `site/` كله بأمر wrangler |
| حزم المحتوى | ملفات zip على GitHub في release اسمه content-v1 (وكمان نسخة في فولدر `packs/` جوّه الموقع) | نرفع الـ zip و content-index.json |
| تطبيق أندرويد | ملف APK على release اسمه v8.8.3 (وبعده الإصدارات الجديدة) | نبنيه ونوقّعه بمفتاحك mye-med.jks |
| تطبيق ويندوز | exe بيفتح الموقع الحي (Electron رفيع) | غالبًا مش محتاج إعادة بناء، لأنه بيحمّل الموقع الحي |
| بوت تليجرام | Cloudflare Worker اسمه medmaster-bot | نرفع ملف bot/worker.js |

**أهم قاعدة:** الموقع والمحتوى بيتحدّثوا لوحدهم عند الناس، لأن التطبيق (أندرويد وويندوز) بيقرا المحتوى من الموقع الحي. يعني معظم الشغل = تعديل + رفع للموقع، من غير ما تبني APK جديد.

### فين كل ملف في الـ source bundle
- `site/index.html`: التطبيق كله (ملف واحد كبير). `site/data/*.js`: بيانات بتتحمّل عند الطلب. `site/functions/pv.js`: بروكسي الفيديو. `site/version.json`: بيانات التحديث. `site/packs/`: حزم المحتوى.
- `tools/`: سكربتات المحتوى (pharm_add.py وغيره) + DH.js فحص الصحة + gen_publish.sh.
- `android/`: build.py و prep.py (بناء الـ APK) و rel.py (رفع release).
- `bot/worker.js`: كود البوت.
- `3d/`: سكربتات التشريح ثلاثي الأبعاد.

## 1. جهّز اللابتوب (مرة واحدة)

1. نزّل **Node.js LTS** من nodejs.org وثبّته (Next, Next).
2. نزّل **Python 3** من python.org. علّم على "Add Python to PATH" وقت التثبيت.
3. نزّل **Git** من git-scm.com.
4. نزّل **JDK 17** (مثلًا Temurin من adoptium.net). ده اللي فيه `keytool`.
5. نزّل **Android command-line tools** أو ثبّت Android Studio، وبعدين من SDK Manager نزّل **Build-Tools** (فيها `apksigner` و `zipalign`).
6. افتح PowerShell واتأكد:
```
node -v
python --version
git --version
keytool -help
```
7. ثبّت wrangler (أداة Cloudflare):
```
npm install -g wrangler
```
8. فك ضغط الـ source bundle في فولدر، مثلًا `C:\mye-med`.

## 2. التوكنات: إزاي تحطها في PowerShell من غير ما تتسرّب

التوكن بيتحط في متغير مؤقت في نفس نافذة PowerShell، ومبيتكتبش في أي ملف:
```
$env:CLOUDFLARE_API_TOKEN = "الصق_التوكن_هنا"
$env:CLOUDFLARE_ACCOUNT_ID = "bb4e7184eb527fd010fdcb596f4d23ff"
```
(الـ account id مش سر.) بعد ما تقفل النافذة التوكن بيتمسح.

## 3. عدّل الموقع وانشره (Cloudflare Pages)

### 3.1 جرّب محليًا
```
cd C:\mye-med\site
python -m http.server 8080
```
افتح http://localhost:8080 في كروم. اقفل بـ Ctrl+C.
ملحوظة: لو `packs/` فاضي، التطبيق هيطلب الحزم من الإنترنت حسب إعداد التطبيق. للتجربة الكاملة نزّل الحزم من release اسمه content-v1 وحطها في `site/packs/`.

### 3.2 انشر نسخة تجريبية (آمنة، مش بتلمس الموقع الحقيقي)
```
cd C:\mye-med\site
wrangler pages deploy . --project-name=mye-med --branch=test --commit-dirty=true
```
هيطبع لينك زي https://test.mye-med.pages.dev. جرّب عليه.

### 3.3 انشر على الموقع الحقيقي
```
cd C:\mye-med\site
wrangler pages deploy . --project-name=mye-med --branch=main --commit-dirty=true
```
**مهم جدًا:**
- لازم تنشر فولدر `site` كله (النقطة `.`)، لأن الأمر بيستبدل الموقع كله. لو نشرت جزء بس، الباقي هيختفي.
- لازم فولدر `functions` يكون جوّه `site`، لو اتشال فيديوهات الأنبياء هتتأثر.
- بعد النشر استنى دقيقة وافتح الموقع واعمل Ctrl+F5.

### 3.4 تأكد إن كل حاجة سليمة
```
cd C:\mye-med\tools
npm install puppeteer-core
node DH.js
```
المفروض يطلع: cards 559، open fails 0، errs []. (محتاج كروم متثبّت. لو الأمر اشتكى من مسار كروم، عدّل `executablePath` في أول الملف.)

## 4. ارجع لنسخة قديمة (Rollback) لو النشر بوّظ حاجة

أسهل طريقة من المتصفح، من غير أوامر:
1. ادخل dash.cloudflare.com بحسابك.
2. Workers & Pages، ثم مشروع **mye-med**.
3. تبويب **Deployments**. هتلاقي كل النشرات بتاريخها.
4. اختار آخر نشرة كانت شغالة، اضغط النقط التلاتة، ثم **Rollback to this deployment** (لو الخيار مش ظاهر في نشرة معينة، انشر الفولدر القديم تاني بالأمر في 3.3).
5. استنى دقيقة وافتح الموقع.

الإصدارات القديمة من index.html لما بنعدل بنحتفظ بنسخة اسمها `index_ROLLBACK_...html`. انسخ نسخة قبل أي تعديل كبير: `copy index.html index_BACKUP.html`.

## 5. أضف حزمة محتوى (أسئلة/امتحانات/شبتر) وانشرها

**فكرة الحزمة:** كل جزء مادة ليه ملف zip اسمه مثل `pharm-ch5-p1.zip` (المادة-chالفصل-pالجزء). جواه PDFs وفولدر Bank فيه question_bank.json. وفيه ملف `content-index.json` بيقول للتطبيق إيه الموجود (عدد الأسئلة، الامتحانات...).

### 5.0 تجهيز مجلد العمل (مرة واحدة)
السكربتات دلوقتي بتشتغل على أي جهاز: كل المسارات بقت نسبية لمجلد عمل واحد بدل `/tmp`. مجلد العمل هو متغيّر البيئة `MYE_WORK`، ولو مش محطوط بيبقى `%TEMP%\mye` على ويندوز.
1. ثبّت Python 3 و Node.js و Git. للـ PDF ثبّت كمان poppler (لأوامر pdftotext و pdfunite) وضيفه للـ PATH.
2. افتح PowerShell داخل مجلد الريبو وشغّل:
```
$env:MYE_WORK = "C:\mye-work"
py tools\setup_work.py
```
ده بيعمل مجلد العمل وينسخ فيه السكربتات.
3. انسخ نسخة الموقع الحية في `C:\mye-work\recon\prod4` (محتويات مجلد `site` + مجلد `packs` من الإصدار content-v1). انسخ نفس الشكل في `recon\prev883` لو هتبني APK.
4. للرفع بـ wrangler: `cd C:\mye-work\w` ثم `npm i wrangler`.
5. سكربت gen_publish.sh و runpharm.sh بتاعين bash: على ويندوز شغّلهم من **Git Bash** (جاي مع Git). باقي السكربتات بايثون عادية.
**جرّبت إن الملفات تتعمل لها compile وإن setup_work بيشتغل، لكن مجرّبتش الخطوات كاملة على ويندوز فعليًا.**

### 5.1 إضافة أسئلة جديدة لجزء موجود (additive)
الحزمة الجديدة بتيجي ملفها فيه Bank/question_bank_add.json و exam_map_add.json. بالسكربتات:
```
cd C:\mye-med\tools
python pharm_add.py pharm 5 1 C:\path\to\extracted_add_folder
```
(معناها: مادة pharm، فصل 5، جزء 1.) السكربت بيدمج الأسئلة، ويبلّغ عن أسئلة مكررة (من غير ما يمسحها)، ويطلع zip جديد في مجلد العمل (قسم 5.0 تحت). الخطوات دي لازم تتعمل مرة واحدة قبلها.

### 5.2 الرفع (الطريقة السهلة بالمتصفح)
1. ادخل github.com/mye-svg/mye-med/releases واختار release **content-v1**، ثم Edit.
2. **ارفع الملف الجديد الأول**. لو فيه ملف بنفس الاسم، ارفعه باسم مختلف مؤقتًا، وبعدين امسح القديم وغيّر الاسم (أو اطلب مني). **قاعدة:** متمسحش أي ملف من content-v1 من غير ما تكون متأكد، لأن الموقع بيقرا منه.
3. حدّث `content-index.json` بنفس الطريقة (ده أهم ملف: من غيره الأزرار والامتحانات مش هتظهر).
4. انسخ الـ zip و content-index.json في `site\packs\` وانشر الموقع (3.3).
5. شغّل `node DH.js` للتأكد.

### 5.3 تأكد إن الملف اللي اترفع هو نفسه
```
certutil -hashfile pharm-ch5-p1.zip MD5
```
قارنه بالمحمّل من https://mye-med.pages.dev/packs/pharm-ch5-p1.zip (نزّله وشغّل نفس الأمر).

## 6. ابني APK أندرويد ووقّعه بمفتاحك

**الحقيقة:** مفيش مشروع Gradle. الـ APK بيتعمل بأخد APK جاهز (الغلاف)، وتغيير صفحة التطبيق اللي جواه، وتوقيعه. الخطوات:

### 6.1 احفظ مفتاحك
الملف `mye-med.jks` والباسورد بتاعه والاسم المستعار (alias = `mye`). **احتفظ بنسخة في مكانين (فلاشة + سحابة).** لو ضاع، أي تحديث هيحتاج تحذف التطبيق وتنزّله من الأول.
بصمة الشهادة المتوقعة (SHA-256): `B3:5E:B2:52:F8:8C:24:8E:18:1A:E1:3F:0D:BD:AF:56:80:8B:4B:CE:D9:E2:3E:F2:6E:63:80:86:73:2B:0D:01`
تأكد منها:
```
keytool -list -v -keystore mye-med.jks -alias mye
```

### 6.2 الخطوات
1. **ولّد صفحة الأندرويد:** `android\build.py` بياخد موقع كامل (المسار P في أول الملف) ويطلّع `index-android8.html` فيها كل الداتا مضمّنة. عدّل أول سطرين (`P=` مكان فولدر site، `O=` فولدر الإخراج) ثم:
```
cd C:\mye-med\android
python build.py
```
2. **حط الصفحة في الغلاف وغيّر رقم الإصدار:** `prep.py` بياخد الـ APK الغلاف (المتغير src) ويحط الصفحة وصور dis/rad/ospe ويغيّر versionCode و versionName. عدّل في الملف: مسار src (الغلاف، هتلاقيه في release مشروع المصدر)، رقم الإصدار الجديد (versionCode لازم يكبر في كل إصدار، والـ versionName نص زي 8.9.0)، ثم:
```
python prep.py
```
هيطلع `app-unsigned.apk`.
3. **محاذاة وتوقيع** (من فولدر build-tools، مثلًا `C:\Android\build-tools\34.0.0`):
```
zipalign -p 4 app-unsigned.apk app-al.apk
apksigner sign --ks C:\keys\mye-med.jks --ks-key-alias mye --out mye-med-android-8.9.0.apk app-al.apk
apksigner verify --print-certs mye-med-android-8.9.0.apk
```
هيسألك عن باسورد الـ keystore. تأكد إن SHA-256 في النتيجة هو اللي في 6.1.
4. **جرّبه على موبايل** قبل ما تنشره (حمّله واتأكد إنه بيفتح والتقدم شغال).
5. **انشره:** على GitHub، Releases، Draft a new release، tag جديد (مثلًا v8.9.0)، ارفع الـ APK باسم **فيه رقم الإصدار** `mye-med-android-8.9.0.apk`، وخلّيه Latest. (الاسم بدون رقم بيعمل مشاكل مع الكاش.)
6. حدّث `site\version.json` (قسم 8) وانشر الموقع.

ملاحظة: مسارات prep.py و build.py بقت على مجلد العمل (قسم 5.0): حط الـ APK الأساسي في `apk\final869.apk`. لم أجرّب خطوات البناء على ويندوز، فاطلب مني أبني لك الـ APK لو عايز مضمون.

### الانتقال لمفتاحك الجديد (مرة واحدة)
الـ APK الموقّع بمفتاح جديد **مش هيتثبّت فوق** الإصدار القديم. لازم المستخدم يعمل نسخة احتياطية، يمسح التطبيق، ويثبّت الجديد. بعدها التحديثات بتنزل عادي بنفس المفتاح. وفيه ملاحظة بتظهر للمستخدم من الموقع (وقت النشر نضبط version.json بحقل resign).

## 7. تطبيق ويندوز

الـ exe (mye-med-windows-setup.exe على release v8.8.3) بيفتح https://mye-med.pages.dev مباشرة، فأي تحديث للموقع بيوصله لوحده. **مش محتاج تبني exe جديد** إلا لو غيّرت الأيقونة أو الاسم أو سلوك النافذة. الكود الوحيد جواه هو main.js (2.5 KB) بتاع Electron. إعادة البناء (غير مجرّبة هنا لأن بيئة التجميع الأصلية مش في الـ bundle): ثبّت electron-builder، حط main.js وملف offline.html وأيقونة في مشروع Electron، وشغّل `npx electron-builder --win`. لو احتجت ده اطلب مني.
(شغل أذان ويندوز متوقف بقرار سابق: متغيّرش فيه حاجة.)

## 8. تحديث version.json والتحديث داخل التطبيق

الملف `site\version.json` شكله:
```
{"version": "8.8.3", "apk": "رابط_APK", "exe": "رابط_exe"}
```
- لما تنشر APK جديد: غيّر `version` للرقم الجديد، و `apk` للرابط الكامل بالاسم اللي فيه رقم الإصدار، وانشر الموقع.
- التطبيق بيقارن رقمه بالرقم ده، ولو أحدث بيظهر إشعار وشريط تحديث وزر "Check for updates".
- رابط exe بيشاور على `releases/latest/download/mye-med-windows-setup.exe`، يعني لازم آخر release (غير Pre-release) يكون فيه الملف ده، وإلا هيرجع 404.
- **اختبر بعد النشر:** افتح الروابط في المتصفح لازم تنزّل (200).

## 9. بوت تليجرام (medmaster-bot)

- الكود في `bot\worker.js` (ملف مجمّع كبير، حوالي 9 MB).
- **تحذير:** البوت ليه إعدادات في لوحة Cloudflare (متغيرات وأسرار ومخازن بيانات). لو رفعت الكود غلط ممكن الإعدادات دي تتشال. الأمان: ما ترفعش البوت بنفسك من غير ما تفتح النسخة الحالية وتحفظ أسماء الإعدادات (Workers، medmaster-bot، Settings، Variables and Secrets، Bindings). الأفضل تطلب مني.
- لو لازم: dash.cloudflare.com، Workers & Pages، medmaster-bot، **Edit code**، ألصق المحتوى، **Deploy**. ممكن الملف الكبير يتعبّ المحرر، وفي الحالة دي استخدم أداة مختلفة ومش مجرّبة، فاطلب مني.
- لو التوكن بتاع البوت اتسرّب: تليجرام، @BotFather، /mybots، اختار البوت، API Token، **Revoke current token**، وبعدين حدّث السر في إعدادات الـ Worker.

## 10. جدّد التوكنات

| الحاجة | إزاي تجدّدها | ملحوظة |
|---|---|---|
| توكن GitHub (mye-med-release-uploader) | github.com، Settings، Developer settings، Personal access tokens، اعمل توكن جديد بصلاحية Contents: Read and write على المستودعات المطلوبة | ينتهي **2026-12-25**، جدّده قبلها |
| توكن Cloudflare | dash.cloudflare.com، My Profile، API Tokens، Create أو Roll | صلاحيات: Pages Edit و Workers Edit (وD1 لو محتاج) |
| توكن البوت | BotFather كما في قسم 9 | |
| مفتاح Brevo | app.brevo.com، SMTP and API، API keys | |

لو عايزني أنا أستلم التوكن الجديد: قولي، وأنا أبعتلك لينك خزنة، متبعتوش في الشات.

## 11. استكشاف الأخطاء

| العرض | السبب والحل |
|---|---|
| `wrangler` مش معروف | قفل وافتح PowerShell بعد التثبيت، أو `npm install -g wrangler` تاني |
| Authentication error أو Invalid API Token | التوكن منتهي أو ناقص صلاحية. اعمل توكن جديد وحطه في `$env:CLOUDFLARE_API_TOKEN` |
| الموقع نزل بس فيديوهات الأنبياء مش شغالة | فولدر functions ما اترفعش. انشر من جوّه site كله |
| الموقع بقى فاضي أو ناقص | نشرت فولدر غلط. انشر `site` كله أو اعمل Rollback (قسم 4) |
| الأزرار أو الامتحانات مش ظاهرة بعد إضافة حزمة | content-index.json القديم. ارفع الجديد (نفس الاسم) وانشر وجرّب بـ `?z=1` في آخر الرابط |
| حزمة جديدة مش بتتحمّل | تأكد إن اسمها `مادة-chX-pY.zip` وإنها اترفعت لـ release content-v1 |
| ما اتأكدش من اتساق ملف مرفوع | قارن MD5 بالأمر في 5.3 |
| APK مش بيتثبّت: "App not installed" | غالبًا مفتاح التوقيع مختلف عن المثبّت، أو versionCode أقل. امسح القديم بعد نسخة احتياطية |
| `apksigner` مش معروف | استخدم المسار الكامل لفولدر build-tools، أو أضفه لـ PATH |
| `zipalign` فشل بسبب الملف | تأكد إنك بتستخدم `-p 4` وإن الملف هو app-unsigned.apk |
| GitHub بيرجّع 404 لرابط التحميل | الاسم غلط أو الـ release مش Latest (للـ exe) |
| 403 من GitHub وأنا برفع | التوكن منتهي أو بدون صلاحية Contents write |
| الإشعار بالتحديث مش بيظهر | تأكد إن version.json المنشور فيه رقم أكبر من اللي في التطبيق |
| الكاش القديم ظاهر | Ctrl+F5 أو افتح الموقع في نافذة خاصة |

## 12. قواعد المشروع (متنساهاش)
- مصادر رسمية أو مرخّصة أو مفتوحة بس. لا نص قرآن أو حديث أو قراءات مكتوب بنموذج ذكاء اصطناعي. لا تلمس التجويد.
- لا شراء أي حاجة. Cloudflare الخطة المجانية بس.
- التطبيق غير تجاري. الاستثناءات المعتمدة: كتب UCT و Primary Surgery، وأذن داخلية وكلى Z-Anatomy.
- ما تمسحش أي ملف من release اسمه content-v1 من غير تأكد.
- أي تعديل في شكل الموقع: جرّبه على نسخة تجريبية (branch غير main) الأول.
- بعد كل نشر: `node DH.js` لازم يطلع 559 / 0 / 0.

## 13. لو اتلخبطت
ابعتلي (أنا) الخطوة اللي واقف عندها ورسالة الخطأ كاملة، من غير أي توكن. أنا أصلّحها.
