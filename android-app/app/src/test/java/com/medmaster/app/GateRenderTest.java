package com.medmaster.app;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.view.View;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

import java.io.File;
import java.io.FileOutputStream;

/**
 * Draws the shipping first-run screen at phone size in the three states the student passes through.
 * This is the real GateView, the real progress formatting and the real layout; only the byte
 * numbers are supplied, so the screen can be looked at without a device.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 33, qualifiers = "w412dp-h915dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public class GateRenderTest {

    private static final long TOTAL = 117_807_104L; // 112.4 MB: the eight archive files as a zip

    @Test public void drawsTheThreeStates() throws Exception {
        Activity a = Robolectric.buildActivity(Activity.class).create().get();
        // the theme the app ships with, so the frame matches what a device draws
        a.setTheme(android.R.style.Theme_NoTitleBar);

        GateView g = new GateView(a);
        shot(a, g, "gate-1-first-seconds");

        g.setProgress((long) (TOTAL * 0.30), TOTAL, "download");
        shot(a, g, "gate-2-thirty-percent");

        g.setProgress(TOTAL, TOTAL, "unpack");
        shot(a, g, "gate-3-complete-unpacking");
    }

    private static void shot(Activity a, GateView g, String name) throws Exception {
        View root = g.root;
        int w = a.getResources().getDisplayMetrics().widthPixels;
        int h = a.getResources().getDisplayMetrics().heightPixels;
        root.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY));
        root.layout(0, 0, w, h);
        Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);
        c.drawColor(0xFF10151C);
        root.draw(c);
        File out = new File("build/gate-shots", name + ".png");
        out.getParentFile().mkdirs();
        FileOutputStream fos = new FileOutputStream(out);
        bmp.compress(Bitmap.CompressFormat.PNG, 100, fos);
        fos.close();
        System.out.println("GATE SHOT " + out.getAbsolutePath() + " " + w + "x" + h);
    }
}
