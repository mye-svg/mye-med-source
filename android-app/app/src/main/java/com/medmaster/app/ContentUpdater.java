package com.medmaster.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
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

    private ContentUpdater() {}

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
                    JSONObject v = new JSONObject(Net.getString(Net.VERSION_URL, 15000));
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
            File root = contentRoot(app);
            deleteTree(root);
            if (!staging.renameTo(root)) return false;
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
