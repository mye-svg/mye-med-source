package com.medmaster.app;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.os.Build;
import android.webkit.JavascriptInterface;

/**
 * Exposes the installed build's real version to the page as window.MMUpd.
 *
 * Without it the page can only fall back to the APP_VER/APP_CODE constants baked into its
 * JavaScript, which is how an app on 9.0.65 ended up telling the user "current v9.0.55".
 */
public class UpdBridge {
    private final Context ctx;

    UpdBridge(Context c) {
        ctx = c;
    }

    @JavascriptInterface
    public String versionName() {
        try {
            return String.valueOf(ctx.getPackageManager()
                    .getPackageInfo(ctx.getPackageName(), 0).versionName);
        } catch (Throwable t) {
            return BuildConfig.VERSION_NAME;
        }
    }

    @JavascriptInterface
    public int versionCode() {
        try {
            PackageInfo pi = ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0);
            return Build.VERSION.SDK_INT >= 28 ? (int) pi.getLongVersionCode() : pi.versionCode;
        } catch (Throwable t) {
            return BuildConfig.VERSION_CODE;
        }
    }
}
