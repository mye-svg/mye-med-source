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
import android.util.Base64;
import android.util.Log;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import org.json.JSONObject;

import java.io.File;
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;

/** APK update: downloads the newer APK into cache and opens the system installer through FileProvider. */
final class ApkUpdater {
    private static final String TAG = "MYE_APK";

    /** RSA-3072 SPKI of the manifest signing key. The same key is in the Windows main.js. */
    private static final String MANIFEST_PUBKEY_B64 =
        "MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEA1SZr49i+ECqi4HHluTzEZDadfyp/UPCYl65zgTMykGfTdEhe5fekNGdOZxW2fPQvfp1Nf4/oJ4D+t2tm1Nzi/fprieDEBu34T5j1zvVupRRjeC9NQTxYTcqwW1VC/MwHNjCtHZe/VUi600HvdGl6YUgWuhAQuWgHnYAGqbrxap5khu76UVohrD7DLt1u+RWi1s1U4b9D7kMtMoJm7qbyMm0NxTMJWY5cIKdH0oywAPVFum6MHC7aTvEX8LE5uNHthRGQazKShZ8Iq7uHC3KRbuzi7gHPEBwM94YFCjWvxcKbelfRVwYebOitY6jW5vXkmSuiuh8v5D6w+vOFCk0Kg2tpP6Ex0RbXe1UzlifOPe0TfHtSYzKTqFEJlFCcg2ZrtDwQo/7mB9nzdxKJiMwa48SnjmsBzbIc2iO14LMOQZJxk5yHZc9qJTGe197hm8RuDynQvV52O8DbyO4EPU/dlpaOEWW6HpEUSf9DIs3fVgPJkrREKq6uBlZ/RLbzFGBFAgMBAAE=";

    /**
     * version.json carries the hashes we check the APK against, so a rewritten manifest could
     * carry a matching hash. The signature is the only part of that file we can prove we did
     * not write: refuse the update unless the exact bytes verify against the pinned key.
     */
    static boolean verifyManifest(String rawJson, String sigB64) {
        try {
            if (rawJson == null || rawJson.isEmpty() || sigB64 == null || sigB64.isEmpty()) return false;
            byte[] der = Base64.decode(MANIFEST_PUBKEY_B64, Base64.DEFAULT);
            PublicKey pk = KeyFactory.getInstance("RSA").generatePublic(new X509EncodedKeySpec(der));
            Signature sg = Signature.getInstance("SHA256withRSA");
            sg.initVerify(pk);
            sg.update(rawJson.getBytes("UTF-8"));
            return sg.verify(Base64.decode(sigB64.trim(), Base64.DEFAULT));
        } catch (Exception e) {
            Log.w(TAG, "manifest signature check failed: " + e);
            return false;
        }
    }

    private ApkUpdater() {}

    static void checkAsync(final Activity act) {
        final Context app = act.getApplicationContext();
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    final String rawV = Net.getString(Net.VERSION_URL, 15000);
                    final String sigV = Net.getString(Net.VERSION_URL + ".sig", 15000);
                    if (!verifyManifest(rawV, sigV)) {
                        Log.w(TAG, "update refused: version.json signature did not verify");
                        return;
                    }
                    JSONObject v = new JSONObject(rawV);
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
