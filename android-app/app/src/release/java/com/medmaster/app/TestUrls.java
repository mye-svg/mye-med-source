package com.medmaster.app;

import android.content.Context;

/**
 * Release builds. The real addresses, always. There is no preference, no override and no failure
 * switch here, so a release dex cannot be pointed at another manifest even by someone who can write
 * the app's own storage.
 */
final class TestUrls {

    private TestUrls() { }

    static String manifest(Context c) {
        return Net.VERSION_URL;
    }

    static String manifestSig(Context c) {
        return ContentUpdater.MANIFEST_SIG_URL;
    }

    static boolean failRename(Context c) {
        return false;
    }
}
