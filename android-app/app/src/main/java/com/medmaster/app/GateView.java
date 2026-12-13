package com.medmaster.app;

import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import java.util.Locale;

/**
 * The blocking first-run screen: the only thing a student sees until the content archive is on
 * disk and verified. Native views on purpose - it has to draw when the page cannot.
 *
 * Kept as its own class so the exact screen that ships can be rendered and looked at off-device:
 * a screen nobody has seen drawn is a screen nobody has checked.
 */
final class GateView {

    private static final String TITLE = "\u0628\u0646\u062c\u0647\u0651\u0632 \u0627\u0644\u0645\u062d\u062a\u0648\u0649";
    private static final String SUB = "\u0627\u0644\u062a\u0637\u0628\u064a\u0642 \u0628\u064a\u0646\u0632\u0651\u0644 \u0627\u0644\u0645\u062d\u062a\u0648\u0649 \u0627\u0644\u0644\u064a \u0645\u062d\u062a\u0627\u062c\u0647 \u0639\u0634\u0627\u0646 \u064a\u0641\u062a\u062d. \u0633\u064a\u0628 \u0627\u0644\u062a\u0637\u0628\u064a\u0642 \u0645\u0641\u062a\u0648\u062d \u0644\u062d\u062f \u0645\u0627 \u064a\u062e\u0644\u0635.";
    private static final String STARTING = "\u0628\u0646\u062c\u0647\u0651\u0632 \u0627\u0644\u062a\u0646\u0632\u064a\u0644\u2026";
    private static final String RESUMING = "\u0628\u0643\u0645\u0651\u0644 \u0627\u0644\u062a\u0646\u0632\u064a\u0644 \u0627\u0644\u0644\u064a \u0628\u062f\u0623\u2026";
    private static final String UNPACK = "\u0628\u0646\u0631\u0643\u0651\u0628 \u0627\u0644\u0645\u062d\u062a\u0648\u0649\u2026";
    private static final String RETRY = "\u062d\u0627\u0648\u0644 \u062a\u0627\u0646\u064a";
    private static final int BAR_COLOR = 0xFFC8FC3C;   // the app accent, not a new colour
    private static final String FAILED = "\u0627\u0644\u062a\u0646\u0632\u064a\u0644 \u0645\u0643\u0645\u0644\u0634: ";

    final LinearLayout root;
    private final ProgressBar bar;
    private final TextView pct;
    private final TextView note;
    private final Button retry;

    GateView(Context c) {
        float d = c.getResources().getDisplayMetrics().density;
        root = new LinearLayout(c);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        int pad = (int) (28 * d);
        root.setPadding(pad, pad, pad, pad);
        root.setBackgroundColor(0xFF10151C);

        TextView t = new TextView(c);
        t.setText(TITLE);
        t.setTextSize(22f);
        t.setTextColor(0xFFF2F5F8);
        t.setGravity(Gravity.CENTER);
        root.addView(t);

        TextView sub = new TextView(c);
        sub.setText(SUB);
        sub.setTextSize(14f);
        sub.setTextColor(0xFF9FB0C0);
        sub.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        slp.topMargin = pad / 2;
        root.addView(sub, slp);

        bar = new ProgressBar(c, null, android.R.attr.progressBarStyleHorizontal);
        // The app theme is @android:style/Theme.NoTitleBar, which carries no accent of its own, so
        // the platform accent (and the bar colour) would change with Android version and OEM. The
        // colour is pinned to the app's own lime: #c8fc3c, the accent the page already uses
        // (assets/www/atlas/index.html and atlas3d/index.html set it on their chips), and the
        // dominant accent colour measured off the rendered home screen.
        bar.setProgressTintList(android.content.res.ColorStateList.valueOf(BAR_COLOR));
        bar.setMax(100);
        bar.setProgress(0);
        bar.setIndeterminate(true);
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, (int) (10 * d));
        blp.topMargin = pad;
        root.addView(bar, blp);

        pct = new TextView(c);
        pct.setText("0%");   // never a blank line where the number belongs
        pct.setTextSize(16f);
        pct.setTextColor(0xFFF2F5F8);
        pct.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams plp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        plp.topMargin = pad / 3;
        root.addView(pct, plp);

        note = new TextView(c);
        note.setTextSize(13f);
        note.setTextColor(0xFF9FB0C0);
        note.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams nlp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        nlp.topMargin = pad / 2;
        root.addView(note, nlp);

        retry = new Button(c);
        retry.setText(RETRY);
        retry.setVisibility(View.GONE);
        LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rlp.topMargin = pad / 2;
        rlp.gravity = Gravity.CENTER;
        root.addView(retry, rlp);

        setStarting();
    }

    void setStarting() { note.setText(STARTING); }
    void setResuming() { note.setText(RESUMING); }
    void setRetryVisible(boolean v) { retry.setVisibility(v ? View.VISIBLE : View.GONE); }
    void setOnRetry(View.OnClickListener l) { retry.setOnClickListener(l); }

    /** The same numbers the download thread reports: bytes on disk and the total it was told. */
    void setProgress(long got, long total, String phase) {
        double mb = got / 1048576.0;
        if (total > 0) {
            int p = (int) Math.min(100L, Math.round(got * 100.0 / total));
            bar.setIndeterminate(false);
            bar.setProgress(p);
            // the downloaded figure is rounded DOWN to the total's precision: a last frame reading
            // "112.3 / 112 MB" looks like a bug to the person watching it finish
            pct.setText(p + "%  \u00b7  " + String.format(Locale.US, "%.0f", Math.floor(mb))
                    + " / " + String.format(Locale.US, "%.0f", total / 1048576.0) + " MB");
        } else {
            bar.setIndeterminate(true);
            pct.setText(String.format(Locale.US, "%.1f", mb) + " MB");
        }
        if ("unpack".equals(phase)) note.setText(UNPACK);
    }

    void setFailed(String reason) {
        note.setText(FAILED + reason);
        retry.setVisibility(View.VISIBLE);
        bar.setIndeterminate(false);
    }
}
