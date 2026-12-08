package com.medmaster.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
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
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

/**
 * Two WebViews. The bundled copy is shown immediately so the app is never a white screen.
 * A hidden WebView loads the live site at the same time; as soon as the site has painted,
 * it replaces the bundled copy. If the site never loads, the user stays on the bundled copy.
 * There is no timeout that cuts the live load short.
 */
public class MainActivity extends Activity {
    private static final String TAG = "MYE_MAIN";
    private static final String REMOTE = "https://mye-med.pages.dev/";
    private static final long SETTLE_MS = 600L;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private FrameLayout root;
    private WebView localWv;
    private WebView remoteWv;
    private WebView active;
    private boolean swapped = false;

    @SuppressLint({"SetJavaScriptEnabled", "SetJavaScriptCanOpenWindowsAutomatically"})
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);

        remoteWv = new WebView(this);
        remoteWv.setVisibility(View.GONE);
        root.addView(remoteWv, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        localWv = new WebView(this);
        root.addView(localWv, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        setContentView(root);

        tune(localWv);
        tune(remoteWv);

        localWv.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return handleUrl(req.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUrl(Uri.parse(url));
            }
        });
        localWv.setWebChromeClient(new WebChromeClient());
        active = localWv;

        remoteWv.setWebChromeClient(new WebChromeClient());
        remoteWv.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return handleUrl(req.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUrl(Uri.parse(url));
            }
            @Override public WebResourceResponse shouldInterceptRequest(
                    WebView view, WebResourceRequest req) {
                return intercept(req);
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (url != null && url.startsWith(REMOTE)) {
                    // let the page's own first render settle before it becomes visible
                    handler.postDelayed(new Runnable() {
                        @Override public void run() { swapToRemote(); }
                    }, SETTLE_MS);
                }
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req != null && req.isForMainFrame()) {
                    Log.w(TAG, "live site failed: " + err.getDescription());
                    dropRemote();
                }
            }
            @SuppressWarnings("deprecation")
            @Override public void onReceivedError(WebView view, int code, String desc, String failingUrl) {
                if (failingUrl != null && failingUrl.startsWith(REMOTE)) {
                    Log.w(TAG, "live site failed (" + code + "): " + desc);
                    dropRemote();
                }
            }
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest req, WebResourceResponse res) {
                if (req != null && req.isForMainFrame() && res != null && res.getStatusCode() >= 400) {
                    Log.w(TAG, "live site http " + res.getStatusCode());
                    dropRemote();
                }
            }
        });

        // bundled copy first: visible straight away, no waiting
        localWv.loadUrl(ContentUpdater.indexUrl(this));
        // live site in the background: takes over only when it is actually ready
        remoteWv.loadUrl(REMOTE);

        ContentUpdater.checkAsync(this, new ContentUpdater.Callback() {
            @Override public void onContentReady(boolean updated) {
                if (updated && !swapped && localWv != null) {
                    localWv.loadUrl(ContentUpdater.indexUrl(MainActivity.this));
                }
            }
        });
        ApkUpdater.checkAsync(this);
    }

    @SuppressLint({"SetJavaScriptEnabled", "SetJavaScriptCanOpenWindowsAutomatically"})
    private void tune(WebView wv) {
        WebSettings s = wv.getSettings();
        s.setJavaScriptEnabled(true);
        s.setJavaScriptCanOpenWindowsAutomatically(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setAllowFileAccessFromFileURLs(true);
        s.setAllowUniversalAccessFromFileURLs(true);
        try {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        } catch (Throwable ignored) {
        }
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        wv.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(
                    WebView view, WebResourceRequest req) {
                return intercept(req);
            }
        });
    }

    private WebResourceResponse intercept(WebResourceRequest req) {
        try {
            if (req == null || !"GET".equalsIgnoreCase(req.getMethod())) return null;
            String url = req.getUrl() == null ? null : req.getUrl().toString();
            if (url == null || !PackCache.handles(url)) return null;
            return PackCache.get(MainActivity.this, url);
        } catch (Throwable t) {
            return null;
        }
    }

    /** The live site is ready: show it and free the bundled WebView. */
    private void swapToRemote() {
        if (swapped || isFinishing() || remoteWv == null) return;
        swapped = true;
        active = remoteWv;
        remoteWv.setVisibility(View.VISIBLE);
        localWv.setVisibility(View.GONE);
        handler.postDelayed(new Runnable() {
            @Override public void run() {
                if (localWv != null) {
                    root.removeView(localWv);
                    localWv.destroy();
                    localWv = null;
                }
            }
        }, 1500L);
    }

    /** The live site cannot be loaded: stay on the bundled copy and release the extra WebView. */
    private void dropRemote() {
        if (swapped || remoteWv == null) return;
        handler.post(new Runnable() {
            @Override public void run() {
                if (remoteWv != null) {
                    root.removeView(remoteWv);
                    remoteWv.destroy();
                    remoteWv = null;
                }
            }
        });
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

    @Override public void onBackPressed() {
        if (active != null && active.canGoBack()) active.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        for (WebView w : new WebView[]{localWv, remoteWv}) {
            if (w != null) {
                w.setVisibility(View.GONE);
                w.destroy();
            }
        }
        localWv = null;
        remoteWv = null;
        active = null;
        super.onDestroy();
    }
}
