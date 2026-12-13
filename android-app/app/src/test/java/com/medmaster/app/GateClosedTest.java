package com.medmaster.app;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.app.Activity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebView;

import org.junit.After;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

import java.util.concurrent.atomic.AtomicInteger;

/** With the archive absent, onCreate must not build the page or the loopback server. */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 33)
public class GateClosedTest {

    private final ArchiveSync.Launcher real = ArchiveSync.launcher;

    @After public void restore() { ArchiveSync.launcher = real; }

    @Test public void closedGateStartsNeitherThePageNorTheServer() {
        final AtomicInteger started = new AtomicInteger();
        ArchiveSync.launcher = new ArchiveSync.Launcher() {
            @Override public void start(android.content.Context c, ArchiveSync.Progress p) {
                started.incrementAndGet();   // the download would begin here; never the page
            }
        };
        Activity a = Robolectric.buildActivity(MainActivity.class).create().get();
        assertFalse("the loopback server and the WebView must not exist while the gate is closed",
                ((MainActivity) a).shellStartedForTest());
        assertFalse("no WebView may be in the view tree yet", hasWebView(a.getWindow().getDecorView()));
        assertTrue("the download must have been started instead", started.get() == 1);
    }

    private static boolean hasWebView(View v) {
        if (v instanceof WebView) return true;
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0; i < g.getChildCount(); i++) if (hasWebView(g.getChildAt(i))) return true;
        }
        return false;
    }
}
