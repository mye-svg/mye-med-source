package com.medmaster.app;

import android.content.Context;

/**
 * Debug builds only. Lets a test point the manifest fetch at a local server, and lets the swap be
 * made to fail so the rollback path can be exercised.
 *
 * This class does not exist in a release build: src/release carries a TestUrls that returns the real
 * addresses and never reads a preference, so neither the preference name nor the override exists in
 * the release dex at all. Guarding the same code with BuildConfig.DEBUG would not do that, because
 * minifyEnabled is false and the string literals stay in the constant pool.
 */
final class TestUrls {

    private TestUrls() { }

    static String manifest(Context c) {
        String o = c.getSharedPreferences("mye_test", Context.MODE_PRIVATE).getString("manifest_url", "");
        return (o == null || o.isEmpty()) ? Net.VERSION_URL : o;
    }

    static String manifestSig(Context c) {
        String o = c.getSharedPreferences("mye_test", Context.MODE_PRIVATE).getString("manifest_sig_url", "");
        return (o == null || o.isEmpty()) ? ContentUpdater.MANIFEST_SIG_URL : o;
    }

    static boolean failRename(Context c) {
        return c.getSharedPreferences("mye_test", Context.MODE_PRIVATE).getBoolean("fail_rename", false);
    }
}
