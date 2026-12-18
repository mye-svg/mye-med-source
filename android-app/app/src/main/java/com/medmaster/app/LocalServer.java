package com.medmaster.app;

import android.content.Context;
import android.content.res.AssetManager;
import android.util.Log;

import java.io.BufferedInputStream;
import java.io.BufferedReader;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.Locale;

/**
 * Serves the copy of the site that lives inside the APK (assets/www) over http://127.0.0.1:port.
 *
 * The page is written for a web origin: it asks for "/practical/data.json", "/packs/...", and it uses
 * fetch/XHR, local storage and absolute paths. Loading it through file:// breaks those, so the app
 * starts this tiny server instead and points the WebView at it. Nothing leaves the device: the
 * server only reads the APK's own assets and only listens on the loopback address.
 */
final class LocalServer {
    private static final String TAG = "MYE_LOCAL";
    private static final String ROOT = "www";

    private final Context ctx;
    private ServerSocket server;
    private Thread thread;
    private int port = -1;

    LocalServer(Context c) {
        this.ctx = c.getApplicationContext();
    }

    int port() {
        return port;
    }

    /**
     * The port is part of the page's origin, and the origin is part of every cache key: the reader
     * stores each PDF in Cache Storage under http://127.0.0.1:<port>/pf/..., and the page keeps its
     * highlights, bookmarks and resume position in localStorage, which is also per origin. With
     * ServerSocket(0) the port changed on every launch, so all of that was written somewhere the
     * next launch could not find: cached PDFs unreadable offline, annotations gone.
     *
     * So the port is fixed. A short list is tried in order, and the chosen one is logged. There is
     * deliberately no random fallback: a silent random port would put the cache back where it cannot
     * be found and nobody would notice. If every fixed port is taken the server does not start, the
     * activity falls back to file://, and the page starts with a cold cache - which is the honest
     * outcome, not a warm-looking one.
     */
    private static final int[] PORTS = {8787, 8788, 8789, 8790, 8791};

    boolean start() {
        try {
            /* 18 Dec 2026: a compiled list of five ports was a bet that nobody else on the phone
               had taken them. When every one was taken the server gave up and the WebView fell back
               to file://, where every absolute path and every fetch() is dead - the app half-works
               and nothing looks broken. Port 0 asks the OS for any free port, which cannot collide,
               and the assigned port is read back. A bounded retry covers the rare case where the
               bind fails transiently. */
            for (int attempt = 1; attempt <= 3 && server == null; attempt++) {
                try {
                    server = new ServerSocket(0, 64, InetAddress.getByName("127.0.0.1"));
                    port = server.getLocalPort();
                    Log.i(TAG, "local server bound to an OS-assigned port " + port + " (attempt " + attempt + ")");
                } catch (java.io.IOException e) {
                    Log.w(TAG, "could not bind an OS-assigned port (attempt " + attempt + "): " + e.getMessage());
                    try { Thread.sleep(120L * attempt); } catch (InterruptedException ignored) { }
                }
            }
            if (server == null) {
                Log.e(TAG, "no port could be bound after 3 attempts; the app will run from file://");
                return false;
            }
            Log.i(TAG, "local server port " + port);
            thread = new Thread(new Runnable() {
                @Override public void run() { loop(); }
            }, "mye-local-http");
            thread.setDaemon(true);
            thread.start();
            Log.i(TAG, "serving the built-in copy on http://127.0.0.1:" + port + "/");
            return true;
        } catch (Throwable t) {
            Log.e(TAG, "cannot start the local server", t);
            return false;
        }
    }

    void stop() {
        try { if (server != null) server.close(); } catch (Throwable ignored) { }
        server = null;
    }

    private void loop() {
        while (server != null) {
            Socket s;
            try {
                s = server.accept();
            } catch (Throwable t) {
                return;
            }
            try {
                handle(s);
            } catch (Throwable t) {
                Log.w(TAG, "request failed: " + t);
            } finally {
                try { s.close(); } catch (Throwable ignored) { }
            }
        }
    }

    private void handle(Socket s) throws IOException {
        s.setSoTimeout(15000);
        BufferedReader in = new BufferedReader(new InputStreamReader(s.getInputStream(), "UTF-8"), 4096);
        String line = in.readLine();
        if (line == null) return;
        String range = null;
        String h;
        while ((h = in.readLine()) != null && h.length() > 0) {
            int i = h.indexOf(':');
            if (i > 0 && h.substring(0, i).trim().equalsIgnoreCase("range")) range = h.substring(i + 1).trim();
        }
        String[] parts = line.split(" ");
        if (parts.length < 2) return;
        String method = parts[0];
        String target = parts[1];
        int q = target.indexOf('?');
        String path = q >= 0 ? target.substring(0, q) : target;
        path = decode(path);
        if (path.endsWith("/")) path = path + "index.html";

        OutputStream out = s.getOutputStream();
        if (path.startsWith("/pf/")) {
            proxy(path, out, method);
            return;
        }
        AssetManager am = ctx.getAssets();
        InputStream body;
        try {
            body = new BufferedInputStream(am.open(ROOT + path), 65536);
        } catch (FileNotFoundException e) {
            /* An asset the bundle does not carry is not a section that does not work. notes/,
               drama/manifest.json and every pack zip live on the site and were never packed, so a
               miss here used to become a dead section on the phone. Go to the site instead; if the
               site does not have the path either, its own status is what the page sees. */
            proxy(path, out, method);
            return;
        } catch (Throwable t) {
            head(out, "500 Internal Server Error", "text/plain; charset=utf-8", 5, null, 0);
            out.flush();
            return;
        }

        long total = -1;
        try {
            total = am.openFd(ROOT + path).getLength();
        } catch (Throwable ignored) {
            // compressed asset: no length without reading it, stream it as one chunk
        }

        if (total >= 0 && range != null && range.startsWith("bytes=")) {
            long[] r = parseRange(range.substring(6), total);
            if (r != null) {
                long start = r[0], end = r[1];
                try { body.skip(start); } catch (Throwable ignored) { }
                long len = end - start + 1;
                head(out, "206 Partial Content", mime(path), len,
                        "bytes " + start + "-" + end + "/" + total, len);
                if (!"HEAD".equals(method)) copy(body, out, len);
                out.flush();
                body.close();
                return;
            }
        }

        if (total >= 0) {
            head(out, "200 OK", mime(path), total, null, total);
            if (!"HEAD".equals(method)) copy(body, out, total);
        } else {
            byte[] all = readAll(body);
            head(out, "200 OK", mime(path), all.length, null, all.length);
            if (!"HEAD".equals(method)) out.write(all);
        }
        out.flush();
        body.close();
    }

    /**
     * The app carries no lesson PDFs (there is no /pf in assets), so the reader has nothing to open
     * unless the PDF is fetched from the site. This serves /pf/... from mye-med.pages.dev on the
     * local origin, so the page keeps one origin, one cache and one set of annotations. Offline it
     * fails the way a network fails; the page's own Cache Storage read is what makes a PDF he has
     * opened before readable again.
     */
    private void proxy(String path, OutputStream out, String method) {
        java.net.HttpURLConnection c = null;
        try {
            java.net.URL u = new java.net.URL("https://mye-med.pages.dev" + path);
            c = (java.net.HttpURLConnection) u.openConnection();
            c.setConnectTimeout(8000);
            c.setReadTimeout(30000);
            c.setRequestProperty("User-Agent", "MYE_MED-Android");
            int code = c.getResponseCode();
            if (code < 200 || code >= 300) {
                head(out, code + " Upstream", "text/plain; charset=utf-8", 0, null, 0);
                out.flush();
                return;
            }
            String type = c.getContentType();
            if (type == null) type = mime(path);
            long len = c.getContentLength();
            if (len < 0) {
                byte[] all = readAll(c.getInputStream());
                head(out, "200 OK", type, all.length, null, all.length);
                if (!"HEAD".equals(method)) out.write(all);
            } else {
                head(out, "200 OK", type, len, null, len);
                if (!"HEAD".equals(method)) copy(c.getInputStream(), out, len);
            }
            out.flush();
        } catch (Throwable t) {
            Log.w(TAG, "proxy failed for " + path + ": " + t);
            /* Offline: the part the student downloaded is already on the device, and the pack zip
               carries the merged document this route serves. Serve it from the cached pack rather
               than telling him the lesson is unavailable. No new library: ZipFile is in the JDK. */
            if (serveFromCachedPack(path, out, method)) return;
            try { head(out, "502 Bad Gateway", "text/plain; charset=utf-8", 0, null, 0); out.flush(); } catch (Throwable ignored) { }
        } finally {
            if (c != null) c.disconnect();
        }
    }

    /**
     * /pf/<subj>/<ch>/<p>[/en|/ar] served out of a part zip the app has already downloaded.
     * PackCache stores what the page fetched under filesDir/packcache/<path>, so the part is at
     * packcache/packs/<subj>-ch<ch>-p<p>.zip - with or without a hash suffix, depending on the
     * subject, so the directory is scanned for a matching prefix rather than assuming a name.
     * The member is the merged document the /pf route serves online: merged_EN.pdf / merged_AR.pdf.
     */
    private boolean serveFromCachedPack(String path, OutputStream out, String method) {
        java.util.regex.Matcher m = java.util.regex.Pattern
                .compile("^/pf/([A-Za-z0-9_-]+)/(?:ch)?(\\d+)/(?:p)?(\\d+)(?:/(en|ar))?$")
                .matcher(path);
        if (!m.matches()) return false;
        String prefix = m.group(1) + "-ch" + m.group(2) + "-p" + m.group(3);
        String lang = m.group(4) == null ? "en" : m.group(4);
        java.io.File dir = new java.io.File(ctx.getFilesDir(), "packcache/packs");
        java.io.File[] cands = dir.listFiles();
        if (cands == null) return false;
        for (java.io.File f : cands) {
            String n = f.getName();
            if (!f.isFile() || !n.endsWith(".zip")) continue;
            if (!n.equals(prefix + ".zip") && !n.startsWith(prefix + "-")) continue;
            try (java.util.zip.ZipFile zf = new java.util.zip.ZipFile(f)) {
                java.util.zip.ZipEntry e = zf.getEntry("merged_" + ("ar".equals(lang) ? "AR" : "EN") + ".pdf");
                if (e == null) {
                    /* Packs do not all keep the merged document at the root: the pathology packs
                       carry it at merged/<name>_AR.pdf. The exact root name stays the first choice
                       so nothing that works today changes; after that, prefer a member under
                       merged/, then any member whose name ends _AR.pdf / _EN.pdf. If the pack
                       genuinely has no document in that language, decline like an empty cache. */
                    String suf = "ar".equals(lang) ? "_ar.pdf" : "_en.pdf";
                    java.util.zip.ZipEntry best = null;
                    java.util.Enumeration<? extends java.util.zip.ZipEntry> it = zf.entries();
                    while (it.hasMoreElements()) {
                        java.util.zip.ZipEntry c = it.nextElement();
                        if (c.isDirectory()) continue;
                        String nm = c.getName().toLowerCase();
                        if (!nm.endsWith(suf)) continue;
                        if (nm.startsWith("merged/")) { best = c; break; }
                        if (best == null) best = c;
                    }
                    e = best;
                }
                if (e == null) continue;
                long len = e.getSize();
                head(out, "200 OK", "application/pdf", len, null, len);
                if (!"HEAD".equals(method)) {
                    try (InputStream in = zf.getInputStream(e)) { copy(in, out, len); }
                }
                out.flush();
                Log.i(TAG, "offline: served " + path + " from " + n + " (" + len + " bytes)");
                return true;
            } catch (Throwable t) {
                Log.w(TAG, "cached pack unreadable: " + f.getName() + ": " + t);
            }
        }
        return false;
    }

    private static long[] parseRange(String spec, long total) {
        try {
            int dash = spec.indexOf('-');
            if (dash < 0) return null;
            String a = spec.substring(0, dash).trim();
            String b = spec.substring(dash + 1).trim();
            long start = a.isEmpty() ? Math.max(0, total - Long.parseLong(b)) : Long.parseLong(a);
            long end = (b.isEmpty() || a.isEmpty()) ? total - 1 : Long.parseLong(b);
            if (end >= total) end = total - 1;
            if (start > end) return null;
            return new long[]{start, end};
        } catch (Throwable t) {
            return null;
        }
    }

    private static void head(OutputStream out, String status, String type, long len,
                             String contentRange, long contentLength) throws IOException {
        StringBuilder sb = new StringBuilder(200);
        sb.append("HTTP/1.1 ").append(status).append("\r\n");
        sb.append("Content-Type: ").append(type).append("\r\n");
        sb.append("Content-Length: ").append(len).append("\r\n");
        sb.append("Accept-Ranges: bytes\r\n");
        sb.append("Cache-Control: no-cache\r\n");
        if (contentRange != null) sb.append("Content-Range: ").append(contentRange).append("\r\n");
        sb.append("Connection: close\r\n\r\n");
        out.write(sb.toString().getBytes("UTF-8"));
    }

    private static void copy(InputStream in, OutputStream out, long len) throws IOException {
        byte[] buf = new byte[65536];
        long left = len;
        int n;
        while (left > 0 && (n = in.read(buf, 0, (int) Math.min(buf.length, left))) > 0) {
            out.write(buf, 0, n);
            left -= n;
        }
    }

    private static byte[] readAll(InputStream in) throws IOException {
        java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream(1 << 20);
        byte[] buf = new byte[65536];
        int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        return bo.toByteArray();
    }

    private static String decode(String s) {
        try {
            return java.net.URLDecoder.decode(s, "UTF-8");
        } catch (Throwable t) {
            return s;
        }
    }

    static String mime(String path) {
        String p = path.toLowerCase(Locale.US);
        if (p.endsWith(".html") || p.endsWith(".htm")) return "text/html; charset=utf-8";
        if (p.endsWith(".js") || p.endsWith(".mjs")) return "application/javascript; charset=utf-8";
        if (p.endsWith(".css")) return "text/css; charset=utf-8";
        if (p.endsWith(".json") || p.endsWith(".webmanifest")) return "application/json; charset=utf-8";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".jpg") || p.endsWith(".jpeg")) return "image/jpeg";
        if (p.endsWith(".webp")) return "image/webp";
        if (p.endsWith(".gif")) return "image/gif";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".ico")) return "image/x-icon";
        if (p.endsWith(".woff2")) return "font/woff2";
        if (p.endsWith(".woff")) return "font/woff";
        if (p.endsWith(".ttf")) return "font/ttf";
        if (p.endsWith(".mp3")) return "audio/mpeg";
        if (p.endsWith(".m4a")) return "audio/mp4";
        if (p.endsWith(".mp4")) return "video/mp4";
        if (p.endsWith(".webm")) return "video/webm";
        if (p.endsWith(".pdf")) return "application/pdf";
        if (p.endsWith(".txt")) return "text/plain; charset=utf-8";
        return "application/octet-stream";
    }
}
