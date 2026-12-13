package com.medmaster.app;

import android.content.Context;

import com.sun.net.httpserver.HttpServer;

import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Method;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.attribute.PosixFilePermission;
import java.security.MessageDigest;
import java.util.HashSet;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * Plain-JVM test of ContentUpdater.apply() against a real temporary directory tree.
 *
 * The only stand-ins are the Android classes apply() touches: Context (real directories under
 * -Dmye.base, preferences in memory) and Log (prints). The code under test is the committed
 * ContentUpdater, called through reflection because apply() is private. Nothing about the update
 * logic is mocked: the zip is served over a real local HTTP server and hashed by the same Net
 * code the app uses.
 */
public class ApplyJvm {

    static int failures = 0;

    static void check(String name, boolean ok, String detail) {
        System.out.println((ok ? "PASS " : "FAIL ") + name + (detail.isEmpty() ? "" : " - " + detail));
        if (!ok) failures++;
    }

    static String sha256(File f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] b = Files.readAllBytes(f.toPath());
        md.update(b);
        StringBuilder sb = new StringBuilder();
        for (byte x : md.digest()) sb.append(String.format("%02x", x));
        return sb.toString();
    }

    static File makeZip(File dir, String content) throws Exception {
        File zip = new File(dir, "content.zip");
        ZipOutputStream z = new ZipOutputStream(new FileOutputStream(zip));
        z.putNextEntry(new ZipEntry("www/index.html"));
        z.write(content.getBytes("UTF-8"));
        z.closeEntry();
        z.putNextEntry(new ZipEntry("www/extra.txt"));
        z.write("extra".getBytes("UTF-8"));
        z.closeEntry();
        z.close();
        return zip;
    }

    static void write(File f, String s) throws Exception {
        f.getParentFile().mkdirs();
        FileOutputStream o = new FileOutputStream(f);
        o.write(s.getBytes("UTF-8"));
        o.close();
    }

    static String read(File f) throws Exception {
        return f.isFile() ? new String(Files.readAllBytes(f.toPath()), "UTF-8") : "(missing)";
    }

    static void chmod(File f, boolean writable) {
        try {
            Set<PosixFilePermission> p = new HashSet<PosixFilePermission>();
            p.add(PosixFilePermission.OWNER_READ);
            p.add(PosixFilePermission.OWNER_EXECUTE);
            if (writable) p.add(PosixFilePermission.OWNER_WRITE);
            Files.setPosixFilePermissions(f.toPath(), p);
        } catch (Exception e) {
            System.out.println("chmod failed: " + e);
        }
    }

    static boolean apply(Context ctx, String stamp, String url, String sha) throws Exception {
        Method m = ContentUpdater.class.getDeclaredMethod("apply", Context.class, String.class, String.class, String.class);
        m.setAccessible(true);
        return (Boolean) m.invoke(null, ctx, stamp, url, sha);
    }

    public static void main(String[] a) throws Exception {
        String base = System.getProperty("mye.base", "/tmp/applyjvm");
        String pad = new String(new char[1200]).replace('\0', 'x');

        // one real HTTP server for all cases
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        final File serveDir = new File(base, "serve");
        serveDir.mkdirs();
        final File zip = makeZip(serveDir, "NEW-CONTENT " + pad);
        final String sha = sha256(zip);
        server.createContext("/content.zip", ex -> {
            byte[] b = Files.readAllBytes(zip.toPath());
            ex.sendResponseHeaders(200, b.length);
            ex.getResponseBody().write(b);
            ex.close();
        });
        server.start();
        String url = "http://127.0.0.1:" + server.getAddress().getPort() + "/content.zip";
        System.out.println("serving " + url + " sha256 " + sha);

        Context ctx = new Context();
        File root = ContentUpdater.contentRoot(ctx);
        File old = new File(ctx.getFilesDir(), "content-old");

        // ---- case 1: clean update ----
        ContentUpdater.deleteTree(root);
        ContentUpdater.deleteTree(old);
        write(new File(root, "www/index.html"), "OLD-CONTENT " + pad);
        write(new File(root, "www/old-only.txt"), "old");
        String before = read(new File(root, "www/index.html")).substring(0, 11);
        boolean ok1 = apply(ctx, "stamp-1", url, sha);
        String after1 = read(new File(root, "www/index.html"));
        boolean oldGone = !new File(root, "www/old-only.txt").exists();
        check("1 clean update: apply returned true", ok1, "apply=" + ok1);
        check("1 clean update: the new files are the ones on disk", after1.startsWith("NEW-CONTENT"), "before=" + before + " after=" + after1.substring(0, 11));
        check("1 clean update: the old tree is gone", oldGone && !old.exists(), "old-only present=" + new File(root, "www/old-only.txt").exists() + " content-old exists=" + old.exists());

        // ---- case 3: the delete of the old tree fails, the new content must still be live ----
        ContentUpdater.deleteTree(root);
        ContentUpdater.deleteTree(old);
        write(new File(root, "www/index.html"), "OLD-CONTENT " + pad);
        File stuck = new File(root, "www/stuck");
        write(new File(stuck, "keep.txt"), "cannot be deleted");
        chmod(stuck, false); // read+execute only: its contents cannot be unlinked
        boolean ok3 = apply(ctx, "stamp-3", url, sha);
        String after3 = read(new File(root, "www/index.html"));
        chmod(new File(old, "www/stuck"), true); // let the cleanup at the end of the run work
        check("3 delete of the old tree fails: apply still returned true", ok3, "apply=" + ok3);
        check("3 delete of the old tree fails: the new content is live", after3.startsWith("NEW-CONTENT"), "after=" + after3.substring(0, 11));
        check("3 delete of the old tree fails: the update was not rolled back", after3.startsWith("NEW-CONTENT") && old.exists(), "content-old still there=" + old.exists());

        // ---- case 2: the swap cannot start, the previous content must survive ----
        // content-old is occupied by a tree the early cleanup cannot empty, so root cannot be
        // renamed aside; the code must refuse and leave the running content alone.
        ContentUpdater.deleteTree(root);
        ContentUpdater.deleteTree(old);
        write(new File(root, "www/index.html"), "OLD-CONTENT " + pad);
        File stuckOld = new File(old, "keep");
        write(new File(stuckOld, "x.txt"), "in the way");
        chmod(stuckOld, false);
        boolean ok2 = apply(ctx, "stamp-2", url, sha);
        String after2 = read(new File(root, "www/index.html"));
        chmod(stuckOld, true);
        check("2 swap cannot start: apply returned false", !ok2, "apply=" + ok2);
        check("2 swap cannot start: the previous content is still what runs", after2.startsWith("OLD-CONTENT"), "after=" + after2.substring(0, 11));

        // ---- case 4: the final move fails, the previous content must be put back ----
        ContentUpdater.deleteTree(root);
        ContentUpdater.deleteTree(old);
        write(new File(root, "www/index.html"), "OLD-CONTENT " + pad);
        final ContentUpdater.Rename real = ContentUpdater.rename;
        ContentUpdater.rename = new ContentUpdater.Rename() {
            @Override public boolean move(File from, File to) {
                // only the move of the downloaded tree into place fails; the rollback must still work
                if (from.getName().equals("content-staging") && to.getName().equals("content")) return false;
                return real.move(from, to);
            }
        };
        boolean ok4;
        String after4;
        try {
            ok4 = apply(ctx, "stamp-4", url, sha);
            after4 = read(new File(root, "www/index.html"));
        } finally {
            ContentUpdater.rename = real;
        }
        check("4 the final move fails: apply returned false", !ok4, "apply=" + ok4);
        check("4 the final move fails: the previous content is back", after4.startsWith("OLD-CONTENT"), "after=" + after4.substring(0, 11));
        String stamp4 = ctx.getSharedPreferences("mye", 0).getString("content_stamp", "");
        check("4 the final move fails: no stamp was written", !"stamp-4".equals(stamp4), "stamp=" + stamp4);

        server.stop(0);
        System.out.println(failures == 0 ? "ALL APPLY CASES PASSED" : (failures + " APPLY CASE(S) FAILED"));
        System.exit(failures == 0 ? 0 : 1);
    }
}
