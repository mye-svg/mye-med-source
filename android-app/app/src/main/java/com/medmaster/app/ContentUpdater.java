package com.medmaster.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.util.Log;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Content update: reads version.json, downloads the content zip when its stamp is newer than the
 * one already applied, unpacks it into filesDir/content and loads from there next time.
 * Any failure leaves the bundled assets in place.
 */
final class ContentUpdater {
    private static final String TAG = "MYE_CONTENT";
    private static final String PREFS = "mye";
    private static final String KEY_STAMP = "content_stamp";
    private static final String KEY_FAILED = "content_failed_stamp";

    interface Callback { void onContentReady(boolean updated); }

    /** RSA-3072 SPKI of the manifest signing key: the same key the Windows build verifies. */
    private static final String MANIFEST_PUBKEY_B64 =
        "MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEA1SZr49i+ECqi4HHluTzEZDadfyp/UPCYl65zgTMykGfTdEhe5fekNGdOZxW2fPQvfp1Nf4/oJ4D+t2tm1Nzi/fprieDEBu34T5j1zvVupRRjeC9NQTxYTcqwW1VC/MwHNjCtHZe/VUi600HvdGl6YUgWuhAQuWgHnYAGqbrxap5khu76UVohrD7DLt1u+RWi1s1U4b9D7kMtMoJm7qbyMm0NxTMJWY5cIKdH0oywAPVFum6MHC7aTvEX8LE5uNHthRGQazKShZ8Iq7uHC3KRbuzi7gHPEBwM94YFCjWvxcKbelfRVwYebOitY6jW5vXkmSuiuh8v5D6w+vOFCk0Kg2tpP6Ex0RbXe1UzlifOPe0TfHtSYzKTqFEJlFCcg2ZrtDwQo/7mB9nzdxKJiMwa48SnjmsBzbIc2iO14LMOQZJxk5yHZc9qJTGe197hm8RuDynQvV52O8DbyO4EPU/dlpaOEWW6HpEUSf9DIs3fVgPJkrREKq6uBlZ/RLbzFGBFAgMBAAE=";

    /** The RSA signature of version.json. version.json.sig is the Ed25519 one the Windows build uses. */
    static final String MANIFEST_SIG_URL = Net.VERSION_URL + ".rsa.sig";

    private ContentUpdater() {}

    /**
     * True only when these exact bytes verify against the pinned key. Everything downstream - the
     * content hash, the zip url, the version code - comes out of the manifest, so nothing may read
     * the manifest before this returns true. The signature body is base64 text; it is decoded here
     * and its length checked, and the manifest is verified as served, never re-encoded.
     */
    static boolean verifyManifest(byte[] rawManifest, byte[] sigText) {
        try {
            if (rawManifest == null || rawManifest.length == 0) {
                Log.w(TAG, "content update refused: manifest empty");
                return false;
            }
            if (sigText == null || sigText.length == 0) {
                Log.w(TAG, "content update refused: manifest signature missing");
                return false;
            }
            byte[] der = Base64.decode(MANIFEST_PUBKEY_B64, Base64.DEFAULT);
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] fp = md.digest(der);
            StringBuilder hex = new StringBuilder();
            for (int i = 0; i < 8; i++) hex.append(String.format("%02x", fp[i]));
            PublicKey pk = KeyFactory.getInstance("RSA").generatePublic(new X509EncodedKeySpec(der));
            byte[] sig = Base64.decode(new String(sigText, "UTF-8").trim(), Base64.DEFAULT);
            if (sig.length != 384) {
                Log.w(TAG, "content update refused: signature is " + sig.length + " bytes ("
                        + sigText.length + " characters as served), expected 384");
                return false;
            }
            Signature sg = Signature.getInstance("SHA256withRSA");
            sg.initVerify(pk);
            sg.update(rawManifest);
            if (!sg.verify(sig)) {
                Log.w(TAG, "content update refused: manifest signature does not verify against the pinned key over "
                        + rawManifest.length + " bytes (key " + hex + ")");
                return false;
            }
            return true;
        } catch (Throwable t) {
            Log.w(TAG, "content update refused: signature check failed (" + t + ")");
            return false;
        }
    }

    /**
     * The move the update path uses. Package-private and swappable so a test can make the last move
     * fail and prove the rollback path; it is not a build flag, nothing in the app sets it, and the
     * default is File.renameTo. (A subclass override is not possible: apply() is static and this
     * class is final, and neither should change just to be testable.)
     */
    interface Rename { boolean move(File from, File to); }

    static Rename rename = new Rename() {
        @Override public boolean move(File from, File to) { return from.renameTo(to); }
    };

    /** raw bytes of a url, for the manifest and its signature */
    static byte[] fetchBytes(String url, int timeoutMs) throws Exception {
        return Net.getBytes(url, timeoutMs);
    }


    static File contentRoot(Context c) { return new File(c.getFilesDir(), "content"); }

    /** file:// url the WebView should load: downloaded content when present, bundled assets otherwise. */
    static String indexUrl(Context c) {
        File idx = new File(contentRoot(c), "www/index.html");
        if (idx.isFile() && idx.length() > 1024) return "file://" + idx.getAbsolutePath();
        return "file:///android_asset/www/index.html";
    }

    static void checkAsync(final Context ctx, final Callback cb) {
        final Context app = ctx.getApplicationContext();
        new Thread(new Runnable() {
            @Override public void run() {
                boolean updated = false;
                try {
                    SharedPreferences p = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
                    String local = p.getString(KEY_STAMP, "");
                    // the manifest is fetched as bytes and verified before a single field is read:
                    // contentSha256 comes out of this same file, so an unverified manifest would let
                    // whoever wrote it supply both the zip and the hash that blesses it
                    byte[] rawManifest = fetchBytes(Net.VERSION_URL, 15000);
                    byte[] rawSig = null;
                    try {
                        rawSig = fetchBytes(MANIFEST_SIG_URL, 15000);
                    } catch (Throwable t) {
                        Log.w(TAG, "content update refused: manifest signature unavailable (" + t + ")");
                    }
                    if (!verifyManifest(rawManifest, rawSig)) {
                        return;
                    }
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
            // old -> new -> delete: the previous tree is only removed once the new one is in place,
            // so a failed move cannot leave the student on the bundled assets with nothing downloaded
            File root = contentRoot(app);
            File old = new File(app.getFilesDir(), "content-old");
            deleteTree(old);
            boolean hadOld = root.isDirectory() && rename.move(root, old);
            if (root.exists() && !hadOld) {
                Log.w(TAG, "content update refused: cannot set the current content aside");
                return false;
            }
            if (!rename.move(staging, root)) {
                Log.w(TAG, "content update refused: cannot move the new content into place");
                if (hadOld && !rename.move(old, root)) {
                    Log.w(TAG, "content update failed: rollback also failed, the previous content is at " + old);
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
