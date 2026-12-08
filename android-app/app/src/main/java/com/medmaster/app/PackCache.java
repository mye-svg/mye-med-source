package com.medmaster.app;

import android.content.Context;
import android.util.Log;
import android.webkit.WebResourceResponse;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.ByteArrayInputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * Transparent on-disk cache for the site's content packs.
 * The page keeps asking for https://mye-med.pages.dev/packs/... as usual; the first time a file is
 * requested it is downloaded, written to filesDir/packcache and returned; after that it is served
 * from disk, so a subject that has been opened once keeps working with no connection.
 */
final class PackCache {
    private static final String TAG = "MYE_PACKS";
    private static final String HOST = "mye-med.pages.dev";
    private static final long MAX_BYTES = 80L * 1024 * 1024;

    private PackCache() {}

    private static File cacheDir(Context c) {
        File d = new File(c.getFilesDir(), "packcache");
        if (!d.exists()) d.mkdirs();
        return d;
    }

    private static File fileFor(Context c, String path) {
        String clean = path.replaceAll("[^A-Za-z0-9._/-]", "_").replace("..", "_");
        while (clean.startsWith("/")) clean = clean.substring(1);
        File f = new File(cacheDir(c), clean);
        File parent = f.getParentFile();
        if (parent != null && !parent.exists()) parent.mkdirs();
        return f;
    }

    static boolean handles(String url) {
        try {
            URL u = new URL(url);
            if (!HOST.equals(u.getHost())) return false;
            String p = u.getPath();
            return p != null && (p.startsWith("/packs/") || p.startsWith("/practical/"));
        } catch (Throwable t) {
            return false;
        }
    }

    static WebResourceResponse get(Context ctx, String url) {
        String path;
        try {
            path = new URL(url).getPath();
        } catch (Throwable t) {
            return null;
        }
        if (path == null) return null;
        File f = fileFor(ctx, path);
        try {
            if (f.isFile() && f.length() > 0) {
                return new WebResourceResponse(mime(path), null, new java.io.FileInputStream(f));
            }
            HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(8000);
            c.setReadTimeout(20000);
            c.setRequestProperty("User-Agent", "MYE_MED-Android");
            int code = c.getResponseCode();
            if (code < 200 || code >= 300) { c.disconnect(); return null; }
            long len = c.getContentLength();
            InputStream in = c.getInputStream();
            File tmp = new File(f.getAbsolutePath() + ".part");
            FileOutputStream out = new FileOutputStream(tmp);
            byte[] buf = new byte[32768];
            int n; long total = 0;
            while ((n = in.read(buf)) > 0) {
                total += n;
                if (total > MAX_BYTES) { out.close(); in.close(); c.disconnect(); tmp.delete(); return null; }
                out.write(buf, 0, n);
            }
            out.flush(); out.close(); in.close(); c.disconnect();
            if (len > 0 && total != len) { tmp.delete(); return null; }
            if (!tmp.renameTo(f)) { tmp.delete(); return null; }
            Log.i(TAG, "cached " + path + " (" + total + " bytes)");
            return new WebResourceResponse(mime(path), null, new java.io.FileInputStream(f));
        } catch (Throwable t) {
            Log.w(TAG, "cache miss for " + path + ": " + t);
            return null;
        }
    }

    private static String mime(String path) {
        if (path.endsWith(".json")) return "application/json";
        if (path.endsWith(".js")) return "application/javascript";
        if (path.endsWith(".css")) return "text/css";
        if (path.endsWith(".png")) return "image/png";
        if (path.endsWith(".jpg") || path.endsWith(".jpeg")) return "image/jpeg";
        if (path.endsWith(".webp")) return "image/webp";
        if (path.endsWith(".svg")) return "image/svg+xml";
        if (path.endsWith(".zip")) return "application/zip";
        if (path.endsWith(".mp4")) return "video/mp4";
        if (path.endsWith(".mp3")) return "audio/mpeg";
        if (path.endsWith(".pdf")) return "application/pdf";
        return "application/octet-stream";
    }
}
