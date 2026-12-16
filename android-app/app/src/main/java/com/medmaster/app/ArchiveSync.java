package com.medmaster.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.PowerManager;
import android.util.Log;

import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * Downloads the content archive that is no longer shipped inside the APK, with real progress, and
 * resumes where it stopped after the app is backgrounded, killed, or the connection drops.
 *
 * Nothing here is allowed to trust a byte: the manifest is signature-checked before any field is
 * read, the zip is hashed against the manifest before it is unpacked, and the unpacked tree is
 * only accepted when every required archive path is on disk at full size.
 */
final class ArchiveSync {

    private static final String TAG = "MYE_ARCHIVE";
    private static final String PREFS = "mye";
    private static final String KEY_PART_URL = "archive_part_url";

    interface Progress {
        /** phase: "download" or "unpack". total is -1 when the server did not say. */
        void onProgress(long got, long total, String phase);
        void onDone(boolean ok, String reason);
    }

    private static volatile boolean running = false;

    private ArchiveSync() {}

    static boolean isRunning() { return running; }

    /** Does a part file belong to this url? A part from another archive is not a head start. */
    static void deleteRec(File f) { ContentUpdater.deleteTree(f); }

    static boolean partIsFor(String partUrl, String currentUrl) {
        return currentUrl != null && currentUrl.equals(partUrl);
    }

    /** True only when these exact bytes hash to the manifest's sha256. Nothing is unpacked before. */
    static boolean hashOk(File f, String expectedSha) {
        try {
            return f != null && f.isFile() && f.length() > 0 && expectedSha != null
                    && expectedSha.equals(Net.sha256Hex(f));
        } catch (Throwable t) {
            return false;
        }
    }


    /**
     * old -> aside, staging -> live, then delete the aside copy. If the second move fails the
     * first is undone, so a failed update leaves the student on the content they already had
     * rather than on a half tree. Returns false when it could not be done and the tree is back
     * where it started.
     */
    static boolean swapIntoPlace(File staging, File root, File old) {
        ContentUpdater.deleteTree(old);
        boolean hadOld = root.isDirectory() && ContentUpdater.rename.move(root, old);
        if (root.exists() && !hadOld) return false;
        if (!ContentUpdater.rename.move(staging, root)) {
            if (hadOld && !ContentUpdater.rename.move(old, root)) {
                Log.w(TAG, "rollback failed too: the previous content is at " + old);
            }
            return false;
        }
        ContentUpdater.deleteTree(old);
        return true;
    }

    /**
     * Unpacks only a file whose bytes hash to the manifest value, and never leaves a half tree
     * behind. A wrong hash is the one case that must not reach the unpacker at all.
     */
    static boolean unpackIfHashed(File part, String expectedSha, File staging) {
        if (!hashOk(part, expectedSha)) {
            Log.w(TAG, "refusing to unpack " + (part == null ? "null" : part.length() + " bytes")
                    + ": the hash is not the manifest's");
            return false;
        }
        try {
            if (!ContentUpdater.unzip(part, staging)) return false;
        } catch (Throwable t) {
            Log.w(TAG, "unpack failed: " + t);
            return false;
        }
        File idx = new File(staging, "www/index.html");
        return idx.isFile() && idx.length() >= 1024;
    }

    /** Where the download thread is started from; a test swaps it so onCreate can be checked. */
    interface Launcher { void start(Context c, Progress p); }

    static Launcher launcher = new Launcher() {
        @Override public void start(Context c, Progress p) { realStart(c, p); }
    };

    /** Starts the sync once; a second call while one is running is ignored. */
    static void start(Context ctx, Progress p) {
        launcher.start(ctx, p);
    }

    private static void realStart(final Context ctx, final Progress p) {
        if (running) return;
        running = true;
        final Context app = ctx.getApplicationContext();
        new Thread(new Runnable() {
            @Override public void run() {
                boolean ok = false;
                String why = "";
                PowerManager.WakeLock wl = null;
                try {
                    try {
                        PowerManager pm = (PowerManager) app.getSystemService(Context.POWER_SERVICE);
                        if (pm != null) {
                            wl = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "MYE:archive");
                            wl.setReferenceCounted(false);
                            wl.acquire(30 * 60 * 1000L);
                        }
                    } catch (Throwable ignored) {
                    }
                    if (ArchiveGate.complete(app)) {
                        ok = true;
                    } else {
                        why = sync(app, p);
                        ok = why.isEmpty() && ArchiveGate.complete(app);
                        if (ok) why = "";
                        else if (why.isEmpty()) why = "ناقص: " + ArchiveGate.missing(app);
                    }
                } catch (Throwable t) {
                    why = String.valueOf(t);
                    Log.w(TAG, "archive sync failed: " + t);
                } finally {
                    if (wl != null) {
                        try { wl.release(); } catch (Throwable ignored) { }
                    }
                    running = false;
                }
                Log.i(TAG, "archive sync finished ok=" + ok + (why.isEmpty() ? "" : " (" + why + ")"));
                p.onDone(ok, why);
            }
        }, "mye-archive").start();
    }

    /** Returns "" on success, otherwise the reason it stopped. */
    private static String sync(Context app, Progress p) throws Exception {
        // 1. manifest as served, verified against the pinned key before a single field is read
        byte[] rawManifest = ContentUpdater.fetchBytes(Net.VERSION_URL, 20000);
        byte[] rawSig = null;
        try {
            rawSig = ContentUpdater.fetchBytes(ContentUpdater.MANIFEST_SIG_URL, 20000);
        } catch (Throwable t) {
            return "توقيع المانيفست مش موجود (" + t + ")";
        }
        if (!ContentUpdater.verifyManifest(rawManifest, rawSig)) {
            return "المانيفست مش موقّع صح";
        }
        JSONObject v = new JSONObject(new String(rawManifest, "UTF-8"));
        final String zipUrl = v.optString("contentZip", "");
        final String sha = v.optString("contentSha256", "").trim().toLowerCase();
        final String stamp = v.optString("content", "");
        if (zipUrl.isEmpty() || sha.isEmpty()) return "المانيفست مفيهوش رابط أو هاش للمحتوى";

        File dir = new File(app.getCacheDir(), "archive");
        if (!dir.exists() && !dir.mkdirs()) return "مش قادر أجهّز مكان التنزيل";
        File part = new File(dir, "content.zip.part");
        SharedPreferences sp = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE);

        // a part file only belongs to this download if it was started for this same url
        if (part.isFile() && !partIsFor(sp.getString(KEY_PART_URL, ""), zipUrl)) {
            Log.i(TAG, "dropping a part file from a different archive url");
            //noinspection ResultOfMethodCallIgnored
            part.delete();
        }
        sp.edit().putString(KEY_PART_URL, zipUrl).apply();

        // 2. download, resuming from whatever is already on disk
        for (int attempt = 0; attempt < 2; attempt++) {
            long have = part.isFile() ? part.length() : 0L;
            long got = download(zipUrl, part, have, p);
            if (got < 0) {
                if (attempt == 0 && part.isFile()) {
                    // a resumed download that failed outright: try once from zero
                    Log.w(TAG, "resume failed, restarting the download from zero");
                    //noinspection ResultOfMethodCallIgnored
                    part.delete();
                    continue;
                }
                return "التنزيل اتقطع";
            }
            p.onProgress(part.length(), part.length(), "unpack");
            if (hashOk(part, sha)) break;
            Log.w(TAG, "archive hash mismatch on " + part.length() + " bytes, expected " + sha);
            //noinspection ResultOfMethodCallIgnored
            part.delete();
            if (attempt == 1) return "المحتوى اللي نزل مش مطابق للهاش";
        }

        // 3. unpack beside the live tree, then swap; the old tree is only removed once the new is in
        File staging = new File(app.getFilesDir(), "content-staging");
        ContentUpdater.deleteTree(staging);
        if (!unpackIfHashed(part, sha, staging)) return "فك الضغط فشل";
        File idx = new File(staging, "www/index.html");
        if (!idx.isFile() || idx.length() < 1024) return "المحتوى النازل مفيهوش index.html";
        File root = ArchiveGate.root(app);
        File old = new File(app.getFilesDir(), "content-old");
        if (!swapIntoPlace(staging, root, old)) return "مش قادر أبدّل المحتوى";
        ContentUpdater.deleteTree(staging);
        //noinspection ResultOfMethodCallIgnored
        part.delete();
        app.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString("content_stamp", stamp).remove("content_failed_stamp").apply();
        Log.i(TAG, "archive in place: " + stamp);
        return "";
    }

    /**
     * Downloads url into dest, continuing from `have` bytes with a Range request. Returns the
     * total bytes on disk afterwards, or -1 when it failed and the bytes already there are kept
     * so the next attempt can resume. A server that ignores Range is handled by starting over.
     */
    static long download(String url, File dest, long have, Progress p) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(20000);
        c.setReadTimeout(30000);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("User-Agent", "MYE_MED-Android");
        if (have > 0) c.setRequestProperty("Range", "bytes=" + have + "-");
        FileOutputStream out = null;
        try {
            int code = c.getResponseCode();
            boolean resuming = code == 206;
            if (code != 200 && code != 206) throw new Exception("HTTP " + code);
            long total = c.getContentLengthLong() > 0
                    ? (resuming ? have + c.getContentLengthLong() : c.getContentLengthLong())
                    : -1L;
            if (!resuming) have = 0L;
            out = new FileOutputStream(dest, resuming);
            InputStream in = new BufferedInputStream(c.getInputStream(), 65536);
            byte[] buf = new byte[65536];
            long got = have;
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
                got += n;
                p.onProgress(got, total, "download");
            }
            out.flush();
            in.close();
            if (total > 0 && got < total) return -1;
            return got;
        } catch (Throwable t) {
            Log.w(TAG, "download interrupted at " + have + " bytes: " + t);
            return -1;
        } finally {
            if (out != null) try { out.close(); } catch (Throwable ignored) { }
            c.disconnect();
        }
    }
}
