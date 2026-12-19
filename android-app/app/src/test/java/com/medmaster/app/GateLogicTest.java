package com.medmaster.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.content.Context;

import org.junit.After;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.io.File;
import java.io.FileOutputStream;

/**
 * The gate as it ships. The eight archive files are bundled in the APK, so a fresh install is
 * complete and the download screen is unreachable by design - the student opens the app and the
 * page draws itself, with no first-run download.
 *
 * What the gate still protects is the invariant that the build bundles all eight: if make_assets
 * ever drops one, complete() turns false and the app shows the download screen instead of a page
 * that cannot draw itself. That is what these tests check, and why they read the APK rather than
 * only the disk.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 33)
public class GateLogicTest {

    private static Context ctx() { return RuntimeEnvironment.getApplication(); }

    private static void write(String rel, int bytes) throws Exception {
        File f = ArchiveGate.onDisk(ctx(), rel);
        f.getParentFile().mkdirs();
        FileOutputStream out = new FileOutputStream(f);
        out.write(new byte[bytes]);
        out.close();
    }

    @After public void tearDown() {
        ContentUpdater.deleteTree(ArchiveGate.root(ctx()));
    }

    @Test public void aFreshInstallIsCompleteFromTheApk() {
        assertTrue("the archive is bundled, so a fresh install can draw itself",
                ArchiveGate.complete(ctx()));
        assertEquals("nothing may be reported missing on a fresh install",
                "", ArchiveGate.missing(ctx()));
    }

    @Test public void everyRequiredFileIsInsideTheApk() {
        for (String rel : ArchiveGate.REQUIRED) {
            assertTrue("not bundled in the APK, so a fresh install would be gated: " + rel,
                    ArchiveGate.inApk(ctx(), rel));
        }
    }

    @Test public void aDamagedDiskCopyCannotCloseTheGate() throws Exception {
        // an interrupted download leaves zero-length files; they must not take the app below the
        // copy that is already in the APK
        for (String rel : ArchiveGate.REQUIRED) write(rel, 0);
        assertTrue("an empty download must not close the gate over a bundled archive",
                ArchiveGate.complete(ctx()));
        assertFalse("the APK copy is the floor",
                ArchiveGate.missing(ctx()).contains(ArchiveGate.REQUIRED[0]));
    }
}
