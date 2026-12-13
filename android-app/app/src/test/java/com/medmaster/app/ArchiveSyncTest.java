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
import java.io.OutputStream;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.Random;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * The archive download, on the JVM: resume with Range, the part-file guard, and the rule that a
 * file whose hash is not the manifest's never reaches the unpacker. These are the cases that would
 * otherwise be found by a student staring at a screen that does not finish.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 33)
public class ArchiveSyncTest {

    private byte[] payload;
    private File dir;
    private volatile long rangeHeaderSeen = -1;

    private static final ArchiveSync.Progress QUIET = new ArchiveSync.Progress() {
        @Override public void onProgress(long got, long total, String phase) { }
        @Override public void onDone(boolean ok, String reason) { }
    };

    private ServerSocket ss;

    @Before public void setUp() throws Exception {
        payload = new byte[300_000];
        new Random(7).nextBytes(payload);
        dir = new File("build/archivetest");
        ArchiveSync.deleteRec(dir);

        // a plain socket server: android.jar carries no com.sun.net.httpserver, and the point here
        // is to speak the two headers the download depends on (Range in, Content-Range out)
        ss = new ServerSocket(0, 4, InetAddress.getByName("127.0.0.1"));
        Thread t = new Thread(new Runnable() {
            @Override public void run() {
                while (!ss.isClosed()) {
                    Socket s = null;
                    try {
                        s = ss.accept();
                        serve(s);
                    } catch (Throwable e) {
                        return;
                    } finally {
                        if (s != null) try { s.close(); } catch (Throwable ignored) { }
                    }
                }
            }
        }, "range-server");
        t.setDaemon(true);
        t.start();
    }

    private void serve(Socket s) throws Exception {
        InputStream in = new BufferedInputStream(s.getInputStream());
        StringBuilder head = new StringBuilder();
        int c;
        while ((c = in.read()) >= 0) {
            head.append((char) c);
            if (head.length() >= 4 && head.substring(head.length() - 4).equals("\r\n\r\n")) break;
        }
        long from = 0;
        for (String line : head.toString().split("\r\n")) {
            if (line.toLowerCase().startsWith("range:")) {
                String v = line.substring(line.indexOf('=') + 1).trim();
                from = Long.parseLong(v.substring(0, v.indexOf('-')));
                rangeHeaderSeen = from;
            }
        }
        int len = payload.length - (int) from;
        BufferedOutputStream out = new BufferedOutputStream(s.getOutputStream());
        StringBuilder h = new StringBuilder();
        if (from > 0) {
            h.append("HTTP/1.1 206 Partial Content\r\n");
            h.append("Content-Range: bytes ").append(from).append("-")
                    .append(payload.length - 1).append("/").append(payload.length).append("\r\n");
        } else {
            h.append("HTTP/1.1 200 OK\r\n");
        }
        h.append("Content-Type: application/zip\r\n");
        h.append("Accept-Ranges: bytes\r\n");
        h.append("Content-Length: ").append(len).append("\r\n");
        h.append("Connection: close\r\n\r\n");
        out.write(h.toString().getBytes("ISO-8859-1"));
        out.write(payload, (int) from, len);
        out.flush();
    }

    @After public void tearDown() {
        try { if (ss != null) ss.close(); } catch (Throwable ignored) { }
        ArchiveSync.deleteRec(dir);
    }

    @Test public void resumesFromTheBytesAlreadyOnDisk() throws Exception {
        File part = new File(dir, "content.zip.part");
        dir.mkdirs();
        // 120_000 bytes already there, as if the app had been killed mid-download
        FileOutputStream out = new FileOutputStream(part);
        out.write(payload, 0, 120_000);
        out.close();
        String url = "http://127.0.0.1:" + ss.getLocalPort() + "/c.zip";
        long got = ArchiveSync.download(url, part, part.length(), QUIET);
        assertEquals("the whole file must be on disk", payload.length, got);
        assertEquals("it must ask for the rest, not the whole file", 120_000L, rangeHeaderSeen);
        assertEquals("the resumed bytes must be the right bytes",
                Net.sha256Hex(part), sha256Of(payload));
    }

    @Test public void partFromAnotherUrlIsNotAHeadStart() {
        assertTrue(ArchiveSync.partIsFor("https://x/content-a.zip", "https://x/content-a.zip"));
        assertFalse(ArchiveSync.partIsFor("https://x/content-a.zip", "https://x/content-b.zip"));
        assertFalse("no remembered url means nothing to resume", ArchiveSync.partIsFor("", "https://x/a.zip"));
    }

    @Test public void aPartThatResumesToTheRightHashIsAccepted() throws Exception {
        File part = new File(dir, "ok.part");
        dir.mkdirs();
        FileOutputStream out = new FileOutputStream(part);
        out.write(payload);
        out.close();
        assertTrue(ArchiveSync.hashOk(part, sha256Of(payload)));
    }

    @Test public void aPartWithTheWrongHashIsNeverUnpacked() throws Exception {
        File part = new File(dir, "bad.zip");
        File staging = new File(dir, "staging");
        dir.mkdirs();
        ZipOutputStream z = new ZipOutputStream(new FileOutputStream(part));
        z.putNextEntry(new ZipEntry("www/index.html"));
        z.write(new byte[4096]);
        z.closeEntry();
        z.close();
        String expected = sha256Of(payload); // not the zip's hash
        assertFalse(ArchiveSync.hashOk(part, expected));
        assertFalse("a wrong hash must not reach the unpacker",
                ArchiveSync.unpackIfHashed(part, expected, staging));
        assertFalse("and it must leave nothing unpacked", new File(staging, "www/index.html").exists());
    }

    @Test public void aPartWithTheRightHashIsUnpacked() throws Exception {
        File part = new File(dir, "good.zip");
        File staging = new File(dir, "staging");
        dir.mkdirs();
        ZipOutputStream z = new ZipOutputStream(new FileOutputStream(part));
        z.putNextEntry(new ZipEntry("www/index.html"));
        byte[] html = new byte[4096];
        java.util.Arrays.fill(html, (byte) 'a');
        z.write(html);
        z.closeEntry();
        z.close();
        assertTrue(ArchiveSync.unpackIfHashed(part, Net.sha256Hex(part), staging));
        assertTrue(new File(staging, "www/index.html").isFile());
    }

    private static String sha256Of(byte[] bytes) throws Exception {
        File f = File.createTempFile("sha", ".bin");
        FileOutputStream out = new FileOutputStream(f);
        out.write(bytes);
        out.close();
        String h = Net.sha256Hex(f);
        f.delete();
        return h;
    }
}
