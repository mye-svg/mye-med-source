package com.medmaster.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.util.Log;

import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Content update: reads version.json, downloads the content zip when its stamp is newer than the
 * one already applied, unpacks it into filesDir/content and loads from there next time.
 * Any failure leaves the bundled assets in place.
 *
 * PATCH (manifest signature): the hashes in version.json are only worth something if the manifest
 * itself can be proven. Before this patch the zip was checked against contentSha256 taken from the
 * same manifest, so whoever could rewrite the site could serve their own zip with a matching hash
 * and their HTML/JS would run inside the app from file://. The manifest bytes are now verified
 * against the RSA-3072 key built into the app BEFORE anything inside them is read, and a manifest
 * that is not signed by that key is not an update offer at all: nothing is downloaded, nothing is
 * unpacked, files/content is not touched, no stamp is written, and no fallback trusts it anyway.
 */
final class ContentUpdater {
    private static final String TAG = "MYE_CONTENT";
    private static final String PREFS = "mye";
    private static final String KEY_STAMP = "content_stamp";
    private static final String KEY_FAILED = "content_failed_stamp";

    /**
     * RSA-3072 SPKI of the manifest signing key: the same key the site signs version.json with and
     * the same one ApkUpdater carries. It lives here, in code, and never in assets/www or
     * files/content, because a content update replaces both of those: a key stored there would be
     * replaced by the very update it is supposed to check.
     */
    private static final String MANIFEST_PUBKEY_B64 =
        "MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEA0FM72X3Jp8bz/aN12/ffgUvCDltE7gZc6gPmBmeoUs0G/eOaOCS1SBIkptE1ik/Y1rdcfaYtiCFzlR3qgP3C6ZM5B93WjGNcfuDiwQqVkQLkFh/oZYnduvxVoKv9OcvZgptJriAoPayicu5wd4dw18bZnfQ+iKP1B4xd6s3mlcy5FXLdK8O84paZ8PkTcZpVTDxhybNhvVYLUDGFznrUcrun4zc3Kmo4746ZodLxmF+Ks86aUB22H0ZPGX3zSToJWaVTDIpJbDKOJCexYcQ7XI5TsoPzGrDTCWlQ/gNAK8NYkqOPRouKB6LiVNdaIQZ3S1In7RTuRNVgGVRgNCdFF6X39uzutwQ0J96oCTeYAYeJ5ev9WY7RmZ0kGyykWl56X4anCKbI6UI1p/pAzHhF9Rs7kcyGvuo1J4NWchbwYW1+IrGLZs+rJl4XOWo6kqj68beAxxHwQNYep+9nCOLRocXHcbyFKa447JbgNovjGbjzZ4KFsvvLGktPGtiDliVNAgMBAAE=";

    /**
     * SHA-256 of the SPKI DER of the key above, so swapping the constant is caught as well.
     * This is the trust anchor and it is deliberately a separate record from the key it checks.
     * It said 27df86af... against a key that hashes to 845c0267... from 19 Dec 2026: the guard
     * rejected its own key, and any build cut from that source would have refused every update
     * on every device. app/build.gradle now asserts the two agree at build time, so a mismatch
     * fails the build instead of shipping.
     */
    private static final String MANIFEST_PUBKEY_FP =
        "845c0267ee7b52fe4aa3ba3deca1752bc898ba4b805c3eff75df0deec9c1b983";

    /**
     * The RSA signature the site publishes beside the manifest. NOT version.json.sig: that file
     * carries the 64-byte Ed25519 signature the Windows build verifies. This one is 512 characters
     * of Base64 that decode to a 384-byte RSA-3072 signature.
     */
    static final String MANIFEST_SIG_URL = Net.VERSION_URL + ".rsa.sig";

    /** RSA-3072 signature length; anything else is not a signature from our key. */
    private static final int SIG_BYTES = 384;

    interface Callback { void onContentReady(boolean updated); }

    private ContentUpdater() {}

    static File contentRoot(Context c) { return new File(c.getFilesDir(), "content"); }

    /** file:// url the WebView should load: downloaded content when present, bundled assets otherwise. */
    static String indexUrl(Context c) {
        File idx = new File(contentRoot(c), "www/index.html");
        if (idx.isFile() && idx.length() > 1024) return "file://" + idx.getAbsolutePath();
        return "file:///android_asset/www/index.html";
    }

    // ------------------------------------------------------------------ manifest trust

    /** where the manifest comes from: the real address, except in a debug build where a test may set one */
    private static String manifestUrl(Context c) {
        return TestUrls.manifest(c);
    }

    private static String manifestSigUrl(Context c) {
        return TestUrls.manifestSig(c);
    }

    /** the response body as bytes: the signature is over these exact bytes, before any decoding */
    static byte[] fetchBytes(String url, int timeoutMs) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(timeoutMs);
        c.setReadTimeout(timeoutMs);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("User-Agent", "MYE_MED-Android");
        c.setRequestProperty("Cache-Control", "no-store");
        try {
            int code = c.getResponseCode();
            if (code < 200 || code >= 300) throw new Exception("HTTP " + code + " for " + url);
            InputStream in = new BufferedInputStream(c.getInputStream());
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            in.close();
            return out.toByteArray();
        } finally {
            c.disconnect();
        }
    }

    /**
     * True only when the signature is ours and covers exactly these bytes. The length rule is
     * applied after the Base64 decode: the body is 512 characters, the signature is 384 bytes, and
     * comparing the character count to 384 would refuse every manifest the site publishes.
     */
    static boolean verifyManifest(byte[] rawManifest, byte[] sigText) {
        if (rawManifest == null || rawManifest.length == 0) {
            Log.w(TAG, "content update refused: manifest empty");
            return false;
        }
        if (sigText == null || sigText.length == 0) {
            Log.w(TAG, "content update refused: manifest signature missing");
            return false;
        }
        try {
            byte[] der = Base64.decode(MANIFEST_PUBKEY_B64, Base64.DEFAULT);
            String fp = sha256Hex(der);
            if (!MANIFEST_PUBKEY_FP.equalsIgnoreCase(fp)) {
                Log.w(TAG, "content update refused: pinned key fingerprint mismatch, got " + fp);
                return false;
            }
            String body = new String(sigText, "US-ASCII").replaceAll("\\s+", "");
            byte[] sig = Base64.decode(body, Base64.DEFAULT);
            if (sig.length != SIG_BYTES) {
                Log.w(TAG, "content update refused: signature is " + sig.length + " bytes ("
                        + body.length() + " characters as served), expected " + SIG_BYTES);
                return false;
            }
            PublicKey pk = KeyFactory.getInstance("RSA").generatePublic(new X509EncodedKeySpec(der));
            Signature sg = Signature.getInstance("SHA256withRSA");
            sg.initVerify(pk);
            sg.update(rawManifest);
            if (!sg.verify(sig)) {
                Log.w(TAG, "content update refused: manifest signature does not verify against the pinned key over "
                        + rawManifest.length + " bytes");
                return false;
            }
            Log.i(TAG, "manifest signature ok over " + rawManifest.length + " bytes, "
                    + body.length() + " characters -> " + sig.length + " bytes");
            return true;
        } catch (Exception e) {
            Log.w(TAG, "content update refused: signature check failed (" + e + ")");
            return false;
        }
    }

    private static String sha256Hex(byte[] data) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] d = md.digest(data);
        StringBuilder sb = new StringBuilder(d.length * 2);
        for (byte b : d) sb.append(String.format(Locale.US, "%02x", b));
        return sb.toString();
    }

    // ------------------------------------------------------------------ the update

    static void checkAsync(final Context ctx, final Callback cb) {
        final Context app = ctx.getApplicationContext();
        new Thread(new Runnable() {
            @Override public void run() {
                boolean updated = false;
                try {
                    SharedPreferences p = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
                    String local = p.getString(KEY_STAMP, "");
                    // bytes first, and nothing is read out of them until the signature over them verifies
                    byte[] rawManifest = fetchBytes(manifestUrl(app), 15000);
                    byte[] rawSig = null;
                    try {
                        rawSig = fetchBytes(manifestSigUrl(app), 15000);
                    } catch (Throwable t) {
                        Log.w(TAG, "content update refused: manifest signature unavailable (" + t + ")");
                    }
                    if (verifyManifest(rawManifest, rawSig)) {
                        JSONObject v = new JSONObject(new String(rawManifest, "UTF-8"));
                        String remote = v.optString("content", "");
                        String zip = v.optString("contentZip", "");
                        String sha = v.optString("contentSha256", "").trim().toLowerCase();
                        boolean newer = !remote.isEmpty() && !remote.equals(local)
                                && !remote.equals(p.getString(KEY_FAILED, ""));
                        if (newer && !zip.isEmpty()) {
                            updated = apply(app, remote, zip, sha);
                            if (!updated) p.edit().putString(KEY_FAILED, remote).apply();
                        }
                    }
                } catch (Throwable t) {
                    Log.w(TAG, "content check skipped: " + t);
                }
                final boolean u = updated;
                new Handler(Looper.getMainLooper()).post(new Runnable() {
                    @Override public void run() { if (cb != null) cb.onContentReady(u); }
                });
            }
        }, "mye-content").start();
    }

    private static boolean apply(Context app, String stamp, String zipUrl, String expectedSha) {
        File tmp = new File(app.getCacheDir(), "content-dl");
        File staging = new File(app.getFilesDir(), "content-staging");
        try {
            deleteTree(tmp);
            deleteTree(staging);
            File zipFile = new File(tmp, "content.zip");
            Net.download(zipUrl, zipFile, 60000);
            // verify before anything is unpacked or swapped
            if (expectedSha == null || expectedSha.isEmpty()) {
                Log.w(TAG, "content update refused: version.json carries no contentSha256");
                return false;
            }
            String gotSha = Net.sha256Hex(zipFile);
            if (!expectedSha.equals(gotSha)) {
                Log.w(TAG, "content update refused: sha256 " + gotSha + " != " + expectedSha);
                return false;
            }
            if (!unzip(zipFile, staging)) return false;
            File idx = new File(staging, "www/index.html");
            if (!idx.isFile() || idx.length() < 1024) return false;
            File root = contentRoot(app);
            // The live tree is set aside, not deleted: if the new one cannot be moved in, the old one
            // is moved back and the app keeps working. The previous order deleted the live tree first,
            // so a failed rename left the student on the bundled assets with their content gone.
            File old = new File(app.getFilesDir(), "content-old");
            deleteTree(old);
            boolean hadOld = root.exists();
            if (hadOld && !root.renameTo(old)) {
                Log.w(TAG, "content update refused: cannot set the current content aside");
                return false;
            }
            if (TestUrls.failRename(app) || !staging.renameTo(root)) {
                Log.w(TAG, "content update refused: cannot move the new content into place");
                if (hadOld && !old.renameTo(root)) {
                    Log.w(TAG, "content update failed: rollback also failed, the previous content is at " + old);
                } else if (hadOld) {
                    Log.i(TAG, "content update rolled back: the previous content is still in place");
                }
                return false;
            }
            deleteTree(old);
            app.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                    .putString(KEY_STAMP, stamp).remove(KEY_FAILED).apply();
            Log.i(TAG, "content updated to " + stamp);
            return true;
        } catch (Throwable t) {
            Log.w(TAG, "content update failed: " + t);
            return false;
        } finally {
            deleteTree(tmp);
            deleteTree(staging);
        }
    }

    private static boolean unzip(File zip, File dest) throws Exception {
        if (!dest.exists() && !dest.mkdirs()) return false;
        String destPath = dest.getCanonicalPath();
        ZipInputStream zin = new ZipInputStream(new FileInputStream(zip));
        try {
            ZipEntry e;
            byte[] buf = new byte[65536];
            while ((e = zin.getNextEntry()) != null) {
                File out = new File(dest, e.getName());
                if (!out.getCanonicalPath().startsWith(destPath)) continue; // zip-slip guard
                if (e.isDirectory()) { out.mkdirs(); continue; }
                File parent = out.getParentFile();
                if (parent != null && !parent.exists()) parent.mkdirs();
                FileOutputStream fos = new FileOutputStream(out);
                int n;
                while ((n = zin.read(buf)) > 0) fos.write(buf, 0, n);
                fos.flush();
                fos.close();
            }
        } finally {
            zin.close();
        }
        return true;
    }

    static void deleteTree(File f) {
        if (f == null || !f.exists()) return;
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) deleteTree(k);
        //noinspection ResultOfMethodCallIgnored
        f.delete();
    }
}
