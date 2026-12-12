package com.medmaster.app;

import android.content.Context;
import android.content.res.AssetManager;
import android.util.Log;

import java.io.BufferedInputStream;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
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

    boolean start() {
        try {
            server = new ServerSocket(0, 64, InetAddress.getByName("127.0.0.1"));
            port = server.getLocalPort();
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
        String hostHeader = null;
        String h;
        while ((h = in.readLine()) != null && h.length() > 0) {
            int i = h.indexOf(':');
            if (i > 0) {
                String name = h.substring(0, i).trim();
                if (name.equalsIgnoreCase("range")) range = h.substring(i + 1).trim();
                else if (name.equalsIgnoreCase("host")) hostHeader = h.substring(i + 1).trim();
            }
        }
        // loopback only: a page cannot reach this server through a name that resolves to 127.0.0.1
        if (hostHeader == null || !("127.0.0.1:" + port).equalsIgnoreCase(hostHeader)) {
            head(s.getOutputStream(), "403 Forbidden", "text/plain; charset=utf-8", 0, null, 0);
            s.getOutputStream().flush();
            return;
        }
        String[] parts = line.split(" ");
        if (parts.length < 2) return;
        String method = parts[0];
        String target = parts[1];
        int q = target.indexOf('?');
        String path = q >= 0 ? target.substring(0, q) : target;
        path = decode(path);
        if (path.indexOf('\u0000') >= 0 || path.indexOf("..") >= 0) {
            head(s.getOutputStream(), "400 Bad Request", "text/plain; charset=utf-8", 0, null, 0);
            s.getOutputStream().flush();
            return;
        }
        if (path.endsWith("/")) path = path + "index.html";

        // route-style paths such as /drugs are real files named drugs.html in the copy
        if (path.indexOf('.', path.lastIndexOf('/') + 1) < 0) path = path + ".html";
        OutputStream out = s.getOutputStream();
        AssetManager am = ctx.getAssets();
        File contentRoot = new File(ctx.getFilesDir(), "content");
        File onDisk = new File(contentRoot, ROOT + path);
        try {
            String rootCanon = new File(contentRoot, ROOT).getCanonicalPath();
            String diskCanon = onDisk.getCanonicalPath();
            if (!diskCanon.equals(rootCanon) && !diskCanon.startsWith(rootCanon + File.separator)) {
                head(s.getOutputStream(), "403 Forbidden", "text/plain; charset=utf-8", 0, null, 0);
                s.getOutputStream().flush();
                return;
            }
        } catch (Throwable t) {
            head(s.getOutputStream(), "403 Forbidden", "text/plain; charset=utf-8", 0, null, 0);
            s.getOutputStream().flush();
            return;
        }
        InputStream body;
        try {
            if (onDisk.isFile()) body = new BufferedInputStream(new FileInputStream(onDisk), 65536);
            else body = new BufferedInputStream(am.open(ROOT + path), 65536);
        } catch (FileNotFoundException e) {
            // not bundled in the APK: send the WebView to the live copy of the same path
            StringBuilder sb = new StringBuilder(240);
            sb.append("HTTP/1.1 302 Found\r\n");
            sb.append("Location: https://mye-med.pages.dev").append(target).append("\r\n");
            sb.append("Content-Length: 0\r\n");
            sb.append("Cache-Control: no-cache\r\n");
            sb.append("Connection: close\r\n\r\n");
            out.write(sb.toString().getBytes("UTF-8"));
            out.flush();
            return;
        } catch (Throwable t) {
            head(out, "500 Internal Server Error", "text/plain; charset=utf-8", 5, null, 0);
            out.flush();
            return;
        }

        long total = -1;
        try {
            total = onDisk.isFile() ? onDisk.length() : am.openFd(ROOT + path).getLength();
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
