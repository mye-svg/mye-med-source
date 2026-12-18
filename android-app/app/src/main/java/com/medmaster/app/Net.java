package com.medmaster.app;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/** Tiny HTTP helper: no third-party deps, works on every supported API level. */
final class Net {
    static final String VERSION_URL = "https://mye-med.pages.dev/version.json";

    private Net() {}

    /**
     * An update may only be fetched from a host we control or from GitHub's own asset hosts.
     * 18 Dec 2026: taken from the third-party patch set reviewed on that date; the URL in
     * version.json is data, so a manifest that names any other host is not an update offer.
     */
    static boolean isAllowedUpdateUrl(String raw) {
        if (raw == null || raw.isEmpty()) return false;
        try {
            URL u = new URL(raw);
            if (!"https".equalsIgnoreCase(u.getProtocol())) return false;
            String h = u.getHost() == null ? "" : u.getHost().toLowerCase();
            return "mye-med.pages.dev".equals(h)
                    || "github.com".equals(h)
                    || "objects.githubusercontent.com".equals(h);
        } catch (Throwable t) {
            return false;
        }
    }

    static String getString(String url, int timeoutMs) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(timeoutMs);
        c.setReadTimeout(timeoutMs);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("User-Agent", "MYE_MED-Android");
        try {
            int code = c.getResponseCode();
            if (code < 200 || code >= 300) throw new Exception("HTTP " + code + " for " + url);
            InputStream in = new BufferedInputStream(c.getInputStream());
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            in.close();
            return new String(out.toByteArray(), "UTF-8");
        } finally {
            c.disconnect();
        }
    }

    /**
     * Hex sha256 of a file on disk. Both update paths (ApkUpdater for the package, ContentUpdater
     * for the content zip) verify what they downloaded against the hash in version.json before
     * trusting it, and this is the one implementation they share. It was called but missing, so
     * the tree did not compile; adding it here keeps one hash routine rather than two.
     */
    static String sha256Hex(File f) throws Exception {
        java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
        try (java.io.InputStream in = new java.io.FileInputStream(f)) {
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
        }
        StringBuilder sb = new StringBuilder(64);
        for (byte b : md.digest()) sb.append(String.format("%02x", b));
        return sb.toString();
    }

    static void download(String url, File dest, int timeoutMs) throws Exception {
        File parent = dest.getParentFile();
        if (parent != null && !parent.exists()) parent.mkdirs();
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(timeoutMs);
        c.setReadTimeout(timeoutMs);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("User-Agent", "MYE_MED-Android");
        try {
            int code = c.getResponseCode();
            if (code < 200 || code >= 300) throw new Exception("HTTP " + code + " for " + url);
            InputStream in = new BufferedInputStream(c.getInputStream());
            FileOutputStream out = new FileOutputStream(dest);
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            out.flush();
            out.close();
            in.close();
        } finally {
            c.disconnect();
        }
    }
}
