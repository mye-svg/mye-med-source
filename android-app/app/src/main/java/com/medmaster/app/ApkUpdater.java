package com.medmaster.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.Log;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import org.json.JSONObject;

import java.io.File;

/** APK update: downloads the newer APK into cache and opens the system installer through FileProvider. */
final class ApkUpdater {
    private static final String TAG = "MYE_APK";

    private ApkUpdater() {}

    static void checkAsync(final Activity act) {
        final Context app = act.getApplicationContext();
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    // .sig holds the 64-byte Ed25519 signature the Windows build uses; the Android
                    // key is RSA-3072 and its signature is .rsa.sig. Verify the bytes as served, and
                    // verify them before anything is read out of the manifest.
                    final byte[] rawV = ContentUpdater.fetchBytes(Net.VERSION_URL, 15000);
                    byte[] sigV = null;
                    try {
                        sigV = ContentUpdater.fetchBytes(ContentUpdater.MANIFEST_SIG_URL, 15000);
                    } catch (Throwable t) {
                        Log.w(TAG, "update refused: manifest signature unavailable (" + t + ")");
                    }
                    if (!ContentUpdater.verifyManifest(rawV, sigV)) {
                        Log.w(TAG, "update refused: version.json signature did not verify");
                        return;
                    }
                    JSONObject v = new JSONObject(new String(rawV, "UTF-8"));
                    final int remoteCode = v.optInt("versionCode", 0);
                    final String apkUrl = v.optString("apk", "");
                    final String remoteName = v.optString("versionName", "");
                    final String apkSha = v.optString("apkSha256", "").trim().toLowerCase();
                    int localCode = app.getPackageManager().getPackageInfo(app.getPackageName(), 0).versionCode;
                    if (remoteCode <= localCode || apkUrl.isEmpty()) return;
                    final File out = new File(app.getCacheDir(), "apk/update.apk");
                    Net.download(apkUrl, out, 120000);
                    // never offer an installer we cannot prove: the hash comes from version.json
                    if (apkSha.isEmpty()) {
                        Log.w(TAG, "update refused: version.json carries no apkSha256");
                        out.delete();
                        return;
                    }
                    final String got = Net.sha256Hex(out);
                    if (!apkSha.equals(got)) {
                        Log.w(TAG, "update refused: sha256 " + got + " != " + apkSha);
                        out.delete();
                        return;
                    }
                    try {
                        android.content.pm.PackageInfo pi =
                                app.getPackageManager().getPackageArchiveInfo(out.getAbsolutePath(), 0);
                        if (pi == null || !"com.medmaster.app".equals(pi.packageName)) {
                            Log.w(TAG, "update refused: package " + (pi == null ? "unreadable" : pi.packageName));
                            out.delete();
                            return;
                        }
                    } catch (Throwable t) {
                        Log.w(TAG, "update refused: cannot read the package (" + t + ")");
                        out.delete();
                        return;
                    }
                    new Handler(Looper.getMainLooper()).post(new Runnable() {
                        @Override public void run() { prompt(act, out, remoteName, remoteCode); }
                    });
                } catch (Throwable t) {
                    Log.w(TAG, "apk check skipped: " + t);
                }
            }
        }, "mye-apk").start();
    }

    private static void prompt(final Activity act, final File apk, String name, int code) {
        if (act.isFinishing()) return;
        new AlertDialog.Builder(act)
                .setTitle("تحديث جديد متاح")
                .setMessage("نسخة " + (name.isEmpty() ? String.valueOf(code) : name) + " جاهزة للتثبيت.")
                .setPositiveButton("تثبيت", new DialogInterface.OnClickListener() {
                    @Override public void onClick(DialogInterface d, int w) { install(act, apk); }
                })
                .setNegativeButton("لاحقًا", null)
                .show();
    }

    private static void install(Activity act, File apk) {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                    && !act.getPackageManager().canRequestPackageInstalls()) {
                Toast.makeText(act, "اسمح بتثبيت التطبيقات من MYE MED ثم حاول تاني", Toast.LENGTH_LONG).show();
                Intent s = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + act.getPackageName()));
                act.startActivity(s);
                return;
            }
            Uri uri = FileProvider.getUriForFile(act, act.getPackageName() + ".fileprovider", apk);
            Intent i = new Intent(Intent.ACTION_VIEW);
            i.setDataAndType(uri, "application/vnd.android.package-archive");
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            act.startActivity(i);
        } catch (Throwable t) {
            Log.w(TAG, "install failed: " + t);
            Toast.makeText(act, "مش قادر أفتح المثبّت", Toast.LENGTH_LONG).show();
        }
    }
}
