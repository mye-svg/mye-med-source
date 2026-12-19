package com.medmaster.app;

import android.content.Context;

import java.io.File;

/**
 * The archive is the eight large content files. They ship inside the APK, so a fresh install works
 * with no network at all, and this gate is the floor under that: a required path counts as present
 * when it is inside the APK or on disk with real bytes. Only a build that dropped one closes the
 * gate - and then the app shows the download screen and nothing else, no local server, no page, no
 * error page. A student must never land on a page that cannot draw itself.
 */
final class ArchiveGate {

    /** The same list as tools/check_assets.py ARCHIVE_PATHS; the build fails if the two disagree. */
    static final String[] REQUIRED = {
            "data/qpdf-0.js",
            "data/qpdf-1.js",
            "data/spdf-1.js",
            "data/spart-0.js",
            "data/spart-2.js",
            "data/a3dsys-0.js",
            "data/study-notes.json",
            "practical/data.json",
    };

    private ArchiveGate() {}

    static File root(Context c) { return new File(c.getFilesDir(), "content"); }

    /** Where a required path lives: the downloaded content first, then the copy inside the APK. */
    static File onDisk(Context c, String rel) {
        return new File(new File(root(c), "www"), rel);
    }

    static boolean inApk(Context c, String rel) {
        try {
            android.content.res.AssetManager am = c.getAssets();
            String[] kids = am.list(dirOf("www/" + rel));
            String name = baseOf(rel);
            if (kids == null) return false;
            for (String k : kids) if (k.equals(name)) return true;
        } catch (Throwable ignored) {
        }
        return false;
    }

    /**
     * True only when every required path is either inside the APK or on disk with real bytes.
     * A zero-length file is not presence: an interrupted unzip leaves those, and a page that
     * half-loads is the failure this gate exists to prevent.
     */
    static boolean complete(Context c) {
        for (String rel : REQUIRED) {
            if (inApk(c, rel)) continue;
            File f = onDisk(c, rel);
            if (!f.isFile() || f.length() <= 0) return false;
        }
        return true;
    }

    /** Which required paths are still missing, for the log and for the download screen. */
    static String missing(Context c) {
        StringBuilder sb = new StringBuilder();
        for (String rel : REQUIRED) {
            if (inApk(c, rel)) continue;
            File f = onDisk(c, rel);
            if (!f.isFile() || f.length() <= 0) {
                if (sb.length() > 0) sb.append(", ");
                sb.append(rel);
            }
        }
        return sb.toString();
    }

    private static String dirOf(String p) {
        int i = p.lastIndexOf('/');
        return i < 0 ? "" : p.substring(0, i);
    }

    private static String baseOf(String p) {
        int i = p.lastIndexOf('/');
        return i < 0 ? p : p.substring(i + 1);
    }
}
