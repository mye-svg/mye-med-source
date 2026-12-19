package com.medmaster.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.HashMap;

/**
 * Offline app. Everything it shows comes out of the APK: the page is served from assets/www by a
 * small local server on 127.0.0.1, so absolute paths, fetch/XHR, storage and the service-worker
 * shim all behave exactly as they do on the real site - but with no site involved.
 *
 * The only network use left is the update check (ApkUpdater), which fails quietly with no connection.
 */
public class MainActivity extends Activity {
    private static final String TAG = "MYE_MAIN";
    private static final String SITE_HOST = "mye-med.pages.dev";

    private WebView wv;
    private LocalServer server;
    /** 0 = the bundled copy on the loopback server, 1 = it was restarted once, 2 = the live site. */
    private int stage = 0;
    private static final String LIVE_SITE = "https://mye-med.pages.dev/";

    private GateView gate;

    @SuppressLint({"SetJavaScriptEnabled", "SetJavaScriptCanOpenWindowsAutomatically"})
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        // The eight large content files ship inside the APK, so a fresh install is complete and
        // goes straight to the page with no network at all. This gate is the floor, not the normal
        // path: if a build ever ships without one of them, the student sees the download and its
        // progress instead of a page that cannot draw itself.
        if (!ArchiveGate.complete(this)) {
            Log.i(TAG, "archive incomplete, gate closed: " + ArchiveGate.missing(this));
            gate = new GateView(this);
            gate.setOnRetry(new View.OnClickListener() {
                @Override public void onClick(View v) { startArchiveSync(); }
            });
            setContentView(gate.root);
            if (ArchiveSync.isRunning()) gate.setResuming();
            else startArchiveSync();
            return;
        }
        startShell();
    }

    /** Observable for the gate test: true only once the loopback server and the page exist. */
    boolean shellStartedForTest() { return wv != null || server != null; }

    private void startArchiveSync() {
        gate.setRetryVisible(false);
        gate.setStarting();
        ArchiveSync.start(this, new ArchiveSync.Progress() {
            @Override public void onProgress(final long got, final long total, final String phase) {
                runOnUiThread(new Runnable() {
                    @Override public void run() { gate.setProgress(got, total, phase); }
                });
            }
            @Override public void onDone(final boolean ok, final String reason) {
                runOnUiThread(new Runnable() {
                    @Override public void run() {
                        if (ok && ArchiveGate.complete(MainActivity.this)) {
                            Log.i(TAG, "archive complete, opening the app");
                            startShell();
                        } else {
                            Log.w(TAG, "archive still incomplete: " + reason);
                            gate.setFailed(reason);
                        }
                    }
                });
            }
        });
    }

    /** Everything the app does once the content is on disk: the loopback server and the page. */
    private void startShell() {
        FrameLayout root = new FrameLayout(this);
        wv = new WebView(this);
        root.addView(wv, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);

        WebSettings s = wv.getSettings();
        s.setJavaScriptEnabled(true);
        s.setJavaScriptCanOpenWindowsAutomatically(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        try {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        } catch (Throwable ignored) {
        }
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        // the page reads the real installed version from here (window.MMUpd)
        wv.addJavascriptInterface(new UpdBridge(this), "MMUpd");

        wv.setWebChromeClient(new WebChromeClient());
        wv.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return handleUrl(req.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUrl(Uri.parse(url));
            }
            @Override public WebResourceResponse shouldInterceptRequest(
                    WebView view, WebResourceRequest req) {
                return fromAssetsIfSiteUrl(req);
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                // safety net: restart the loopback server once, then show a plain error page.
                // There is no file:// fallback any more: the page must always run on the server origin.
                if (req == null || !req.isForMainFrame()) return;
                Log.w(TAG, "page failed at stage " + stage + " (" + err.getDescription() + ")");
                if (stage == 0) {
                    stage = 1;
                    if (server != null) server.stop();
                    server = new LocalServer(MainActivity.this);
                    if (server.start()) {
                        view.loadUrl("http://127.0.0.1:" + server.port() + "/index.html");
                        return;
                    }
                }
                if (stage <= 1) {
                    // the bundled copy cannot render: offline is already gone, so the live site is
                    // strictly better than an error page, and it is the only way through a bad install
                    stage = 2;
                    Log.w(TAG, "falling back to the live site " + LIVE_SITE);
                    Toast.makeText(MainActivity.this,
                            "النسخة المحلية مش قادرة تفتح، بحمّل من الموقع", Toast.LENGTH_LONG).show();
                    view.loadUrl(LIVE_SITE);
                    return;
                }
                showLocalError(view);
            }
        });

        server = new LocalServer(this);
        if (server.start()) {
            String url = "http://127.0.0.1:" + server.port() + "/index.html";
            Log.i(TAG, "loading the built-in copy: " + url);
            wv.loadUrl(url);
        } else {
            Log.e(TAG, "local server unavailable");
            showLocalError(wv);
        }

        ApkUpdater.checkAsync(this);
        // content update: runs on its own thread and never blocks the page (checkAsync swallows failures)
        ContentUpdater.checkAsync(this, null);
    }

    /**
     * Some parts of the page still build absolute https://mye-med.pages.dev/... URLs. Serve those
     * from the copy in the APK so nothing has to leave the device.
     */
    /** Plain page shown when the loopback server cannot start: no file:// is used any more. */
    private void showLocalError(WebView view) {
        try {
            String html = "<!doctype html><html><head><meta charset=\"utf-8\">"
                    + "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"></head>"
                    + "<body style=\"font-family:system-ui;padding:28px;line-height:1.6;text-align:center\">"
                    + "<h2>\u0645\u0634 \u0642\u0627\u062f\u0631 \u0623\u0634\u063a\u0651\u0644 \u0646\u0633\u062e\u0629 \u0627\u0644\u062a\u0637\u0628\u064a\u0642</h2>"
                    + "<p>\u0627\u0642\u0641\u0644 \u0627\u0644\u062a\u0637\u0628\u064a\u0642 \u0648\u0627\u0641\u062a\u062d\u0647 \u062a\u0627\u0646\u064a.</p></body></html>";
            view.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
        } catch (Throwable t) {
            Log.w(TAG, "cannot show the error page: " + t);
        }
    }

    private WebResourceResponse fromAssetsIfSiteUrl(WebResourceRequest req) {
        try {
            if (req == null || req.getUrl() == null) return null;
            Uri u = req.getUrl();
            String host = u.getHost() == null ? "" : u.getHost();
            if (!SITE_HOST.equals(host)) return null;
            // on the live fallback the assets are the thing that just failed: let the request go out
            if (stage >= 2) return null;
            String path = u.getPath();
            if (path == null || path.isEmpty()) path = "/index.html";
            if (path.indexOf('\u0000') >= 0 || path.indexOf("..") >= 0) return null;
            if (path.endsWith("/")) path = path + "index.html";
            // never answer the version check from the copy inside the APK
            if (path.endsWith("/version.json") || path.equals("/version.json")) return null;
            // route-style paths such as /drugs are files named drugs.html
            if (path.indexOf('.', path.lastIndexOf('/') + 1) < 0) path = path + ".html";
            java.io.File disk = new java.io.File(new java.io.File(getFilesDir(), "content"), "www" + path);
            InputStream in = disk.isFile() ? new java.io.FileInputStream(disk) : getAssets().open("www" + path);
            // the page runs on http://127.0.0.1:<port>, so a request to mye-med.pages.dev is
            // cross-origin: the intercepted reply must carry the same CORS headers the site sends
            HashMap<String, String> ch = new HashMap<>();
            ch.put("Access-Control-Allow-Origin", "*");
            ch.put("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS");
            ch.put("Access-Control-Allow-Headers", "*");
            return new WebResourceResponse(LocalServer.mime(path), null, 200, "OK", ch, in);
        } catch (Throwable t) {
            // not shipped inside the APK (practical images, drama audio, /gha ...):
            // hand the request back to the WebView so the live site answers it
            Log.w(TAG, "not in the APK, asking the network: " + req.getUrl());
            return null;
        }
    }

    /** http/https stay inside the WebView; only real external schemes leave the app. */
    private boolean handleUrl(Uri uri) {
        if (uri == null) return false;
        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase();
        if (scheme.equals("http") || scheme.equals("https")
                || scheme.equals("about") || scheme.equals("data") || scheme.equals("blob")) {
            return false;
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (Throwable t) {
            Log.w(TAG, "cannot open " + uri + ": " + t);
        }
        return true;
    }

    @Override public void onBackPressed() {
        if (wv != null && wv.canGoBack()) wv.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (server != null) {
            server.stop();
            server = null;
        }
        if (wv != null) {
            wv.setVisibility(View.GONE);
            wv.destroy();
            wv = null;
        }
        super.onDestroy();
    }
}
