package android.util;

/** JVM stand-in for the Android class, so the real ContentUpdater source can run off-device. */
public class Base64 {
    public static final int DEFAULT = 0;
    public static final int NO_WRAP = 2;

    public static byte[] decode(String in, int flags) {
        return java.util.Base64.getMimeDecoder().decode(in);
    }

    public static byte[] decode(byte[] in, int flags) {
        return java.util.Base64.getMimeDecoder().decode(in);
    }
}
