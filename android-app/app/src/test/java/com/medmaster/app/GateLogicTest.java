package com.medmaster.app;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import android.content.Context;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.io.File;
import java.io.FileOutputStream;

/** The gate's condition, checked the way the app checks it: bytes on disk, not a flag. */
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

    @Test public void emptyInstallIsClosed() {
        assertFalse("a fresh install has no archive", ArchiveGate.complete(ctx()));
    }

    @Test public void oneMissingFileKeepsItClosed() throws Exception {
        for (String rel : ArchiveGate.REQUIRED) write(rel, 16);
        assertTrue(ArchiveGate.complete(ctx()));
        ArchiveGate.onDisk(ctx(), ArchiveGate.REQUIRED[3]).delete();
        assertFalse("a hole in the archive must keep the gate shut", ArchiveGate.complete(ctx()));
        assertTrue(ArchiveGate.missing(ctx()).contains(ArchiveGate.REQUIRED[3]));
    }

    @Test public void zeroLengthFileIsNotPresence() throws Exception {
        for (String rel : ArchiveGate.REQUIRED) write(rel, 16);
        write(ArchiveGate.REQUIRED[0], 0);
        assertFalse("an interrupted unzip leaves empty files, not content",
                ArchiveGate.complete(ctx()));
    }
}
