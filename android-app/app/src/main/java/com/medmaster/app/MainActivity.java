package com.medmaster.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.NetworkInfo;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

public class MainActivity extends Activity {
    private static final String TAG = "MYE_MAIN";
    private static final String REMOTE = "https://mye-med.pages.dev/";
    private static final long REMOTE_TIMEOUT_MS = 4500L;

    private WebView wv;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean remoteFinished = false;
    private boolean fellBack = false;

    private final Runnable watchdog = new Runnable() {
        @Override public void run() {
            if (!remoteFinished && !fellBack) {
                Log.i(TAG, "remote did not finish in time, using the bundled copy");
                loadLocal();
            }
        }
    };

    @SuppressLint("SetJavaScriptEnabled")
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout root = new FrameLayout(this);
        wv = new WebView(this);
        root.addView(wv, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);

        WebSettings s = wv.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        wv.setWebChromeClient(new WebChromeClient());
        wv.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return handleUrl(req.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUrl(Uri.parse(url));
            }
            @Override public android.webkit.WebResourceResponse shouldInterceptRequest(
                    WebView view, WebResourceRequest req) {
                try {
                    if (req == null || !"GET".equalsIgnoreCase(req.getMethod())) return null;
                    String url = req.getUrl() == null ? null : req.getUrl().toString();
                    if (url == null || !PackCache.handles(url)) return null;
                    return PackCache.get(MainActivity.this, url);
                } catch (Throwable t) {
                    return null;
                }
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (url != null && url.startsWith(REMOTE)) {
                    remoteFinished = true;
                    handler.removeCallbacks(watchdog);
                }
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req != null && req.isForMainFrame() && !fellBack) {
                    Log.w(TAG, "remote failed: " + err.getDescription());
                    loadLocal();
                }
            }
            @SuppressWarnings("deprecation")
            @Override public void onReceivedError(WebView view, int code, String desc, String failingUrl) {
                if (!fellBack && failingUrl != null && failingUrl.startsWith(REMOTE)) loadLocal();
            }
        });

        if (hasNetwork()) {
            handler.postDelayed(watchdog, REMOTE_TIMEOUT_MS);
            wv.loadUrl(REMOTE);
        } else {
            loadLocal();
        }

        ContentUpdater.checkAsync(this, new ContentUpdater.Callback() {
            @Override public void onContentReady(boolean updated) {
                if (updated && wv != null && !remoteFinished && fellBack) loadLocal();
            }
        });
        ApkUpdater.checkAsync(this);
    }

    private boolean hasNetwork() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
            if (cm == null) return false;
            NetworkInfo ni = cm.getActiveNetworkInfo();
            return ni != null && ni.isConnected();
        } catch (Throwable t) {
            return false;
        }
    }

    /** http/https stay inside the WebView; only real external schemes leave the app. */
    private boolean handleUrl(Uri uri) {
        if (uri == null) return false;
        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase();
        if (scheme.equals("http") || scheme.equals("https") || scheme.equals("file")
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

    private void loadLocal() {
        if (fellBack) return;
        fellBack = true;
        handler.removeCallbacks(watchdog);
        try {
            wv.loadUrl(ContentUpdater.indexUrl(this));
        } catch (Throwable t) {
            Log.w(TAG, "local load failed: " + t);
            wv.loadUrl("file:///android_asset/www/index.html");
        }
    }

    @Override public void onBackPressed() {
        if (wv != null && wv.canGoBack()) wv.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        if (wv != null) {
            wv.setVisibility(View.GONE);
            wv.destroy();
            wv = null;
        }
        super.onDestroy();
    }
}
