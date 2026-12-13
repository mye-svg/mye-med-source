# تشغيل الـauth worker محليًا

`local-fixture.sql` **fixture للاختبار المحلي، مش migration**: اتجمع من الاستعلامات في `worker.mjs`،
مش مرجع، وممنوع يتنفذ على الحي أو على أي قاعدة حقيقية. `IF NOT EXISTS` بس، صفر `DROP`، صفر بيانات.
الأعمدة اللي مش مثبتة من الكود معلّم عليها `UNCONFIRMED` في الملف.

```bash
cp worker.mjs /tmp/authlocal/ && cp local-fixture.sql /tmp/authlocal/fixture.sql
cd /tmp/authlocal
# wrangler.toml: [[d1_databases]] binding="DB" database_name="auth-local" database_id="00000000-..."
npx wrangler d1 execute auth-local --local --file fixture.sql
npx wrangler dev --local --port 8795
```

الكود مش بيتبعت محليًا (مفيش `EMAIL_API_KEY`)، فـ`/api/auth/email/start` بيرد `email_not_configured`
**وبيكتب صف الـOTP برضه**. محليًا بس: اكتب كود معروف في القاعدة المحلية
(`UPDATE otps SET code_hash = sha256("<email>:<code>")`) وكمّل بـ`/api/auth/email/verify`.

## اللي اتأكد بالتشغيل (٢٠٢٦-١٢-١٣)

`start` → ٥٠٣ `email_not_configured` · `verify` بالكود المعروف → توكن · `me` → المستخدم ·
`logout` → `{ok:true}` · `me` بعده → ٤٠١. يعني أعمدة `users`/`sessions`/`otps` كلها اتمرّنت.
