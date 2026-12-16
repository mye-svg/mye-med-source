package com.medmaster.app;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

import java.io.File;
import java.io.FileOutputStream;

/**
 * What an installed app is left with when a content update fails. The tree it already had is the
 * only thing standing between a bad zip and a student opening a shell with nothing, so the
 * rollback is tested, not described.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 33)
public class RollbackTest {

    private File base, root, staging, old;
    private final ContentUpdater.Rename realRename = ContentUpdater.rename;

    @Before public void setUp() throws Exception {
        base = new File("build/rollbacktest");
        ContentUpdater.deleteTree(base);
        root = new File(base, "content");
        staging = new File(base, "content-staging");
        old = new File(base, "content-old");
        write(new File(root, "www/index.html"), "OLD CONTENT");
        write(new File(staging, "www/index.html"), "NEW CONTENT");
    }

    @After public void tearDown() { ContentUpdater.rename = realRename; ContentUpdater.deleteTree(base); }

    @Test public void aGoodUpdateReplacesTheTree() throws Exception {
        assertTrue(ArchiveSync.swapIntoPlace(staging, root, old));
        assertEquals("NEW CONTENT", read(new File(root, "www/index.html")));
        assertFalse("the aside copy is cleaned up", old.exists());
    }

    @Test public void aFailedSwapLeavesTheOldContentInPlace() throws Exception {
        // the staging -> live move fails; the old tree must come back
        ContentUpdater.rename = new ContentUpdater.Rename() {
            @Override public boolean move(File from, File to) {
                if (from.getName().equals("content-staging")) return false;
                return realRename.move(from, to);
            }
        };
        assertFalse(ArchiveSync.swapIntoPlace(staging, root, old));
        assertTrue("the student still has content", new File(root, "www/index.html").isFile());
        assertEquals("and it is the content they already had", "OLD CONTENT", read(new File(root, "www/index.html")));
        assertFalse("nothing was left at the aside path", old.exists());
    }

    @Test public void aSwapThatCannotSetTheOldTreeAsideChangesNothing() throws Exception {
        ContentUpdater.rename = new ContentUpdater.Rename() {
            @Override public boolean move(File from, File to) {
                if (from.getName().equals("content")) return false;
                return realRename.move(from, to);
            }
        };
        assertFalse(ArchiveSync.swapIntoPlace(staging, root, old));
        assertEquals("OLD CONTENT", read(new File(root, "www/index.html")));
    }

    private static void write(File f, String s) throws Exception {
        f.getParentFile().mkdirs();
        FileOutputStream o = new FileOutputStream(f);
        o.write(s.getBytes("UTF-8"));
        o.close();
    }

    private static String read(File f) throws Exception {
        byte[] b = new byte[(int) f.length()];
        java.io.FileInputStream in = new java.io.FileInputStream(f);
        int n = in.read(b);
        in.close();
        return new String(b, 0, n, "UTF-8");
    }
}
