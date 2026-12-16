package com.medmaster.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import android.content.Context;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * The precedence the app actually serves with: a path that exists in the downloaded content is
 * answered from there, and the copy inside the APK is only the fallback. This is the code path a
 * data/*.js or a packs index would travel, so it is the one that decides whether a content update
 * can change a lesson index at all.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 33)
public class PrecedenceTest {

    private LocalServer server;
    private Context ctx;

    @Before public void setUp() throws Exception {
        ctx = RuntimeEnvironment.getApplication();
        ContentUpdater.deleteTree(new File(ctx.getFilesDir(), "content"));
        // the same path exists in both places, with different bytes
        File disk = new File(new File(ctx.getFilesDir(), "content"), "www/precedence-probe.txt");
        disk.getParentFile().mkdirs();
        FileOutputStream o = new FileOutputStream(disk);
        o.write("FROM CONTENT".getBytes("UTF-8"));
        o.close();
        server = new LocalServer(ctx);
        assertTrue("the loopback server must start", server.start());
    }

    @After public void tearDown() {
        if (server != null) server.stop();
        ContentUpdater.deleteTree(new File(ctx.getFilesDir(), "content"));
    }

    private String get(String path) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL("http://127.0.0.1:" + server.port() + path).openConnection();
        c.setConnectTimeout(5000);
        c.setReadTimeout(5000);
        int code = c.getResponseCode();
        InputStream in = c.getInputStream();
        byte[] buf = new byte[4096];
        int n = in.read(buf);
        in.close();
        assertEquals("HTTP " + code + " for " + path, 200, code);
        return new String(buf, 0, Math.max(n, 0), "UTF-8");
    }

    @Test public void contentOnDiskWinsOverTheCopyInsideTheApk() throws Exception {
        assertEquals("FROM CONTENT", get("/precedence-probe.txt"));
    }

    @Test public void aPathOnlyInTheApkIsServedFromTheApk() throws Exception {
        String html = get("/index.html");
        assertTrue("the bundled page is served when nothing has been downloaded",
                html.contains("<html") || html.contains("<!doctype") || html.contains("<!DOCTYPE"));
    }
}
