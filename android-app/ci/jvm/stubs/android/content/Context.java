package android.content;

import java.io.File;
import java.util.HashMap;
import java.util.Map;

/**
 * JVM stand-in with real behaviour: the directories are real directories under a base path, and
 * SharedPreferences keeps its values in memory. Enough for ContentUpdater.apply to run for real.
 */
public class Context {
    public static final int MODE_PRIVATE = 0;

    private static final Map<String, Prefs> PREFS = new HashMap<String, Prefs>();

    public static File base() {
        return new File(System.getProperty("mye.base", "/tmp/jvm-app"));
    }

    public Context getApplicationContext() { return this; }

    public File getFilesDir() { return dir("files"); }

    public File getCacheDir() { return dir("cache"); }

    private static File dir(String name) {
        File f = new File(base(), name);
        if (!f.exists() && !f.mkdirs()) {
            throw new IllegalStateException("cannot create " + f);
        }
        return f;
    }

    /** the two Context members ApkUpdater uses; same shape as the real ones */
    public android.content.pm.PackageManager getPackageManager() { return new android.content.pm.PackageManager(); }

    public String getPackageName() { return "com.medmaster.app"; }

    public SharedPreferences getSharedPreferences(String name, int mode) {
        Prefs p = PREFS.get(name);
        if (p == null) { p = new Prefs(); PREFS.put(name, p); }
        return p;
    }

    /** the in-memory store the app's code sees */
    public static final class Prefs implements SharedPreferences {
        private final Map<String, Object> values = new HashMap<String, Object>();

        public String getString(String key, String def) {
            Object v = values.get(key);
            return v instanceof String ? (String) v : def;
        }

        public boolean getBoolean(String key, boolean def) {
            Object v = values.get(key);
            return v instanceof Boolean ? (Boolean) v : def;
        }

        public Editor edit() { return new Ed(values); }
    }

    private static final class Ed implements SharedPreferences.Editor {
        private final Map<String, Object> values;
        private final Map<String, Object> staged = new HashMap<String, Object>();

        Ed(Map<String, Object> values) { this.values = values; }

        public SharedPreferences.Editor putString(String key, String value) { staged.put(key, value); return this; }
        public SharedPreferences.Editor putBoolean(String key, boolean value) { staged.put(key, Boolean.valueOf(value)); return this; }
        public SharedPreferences.Editor remove(String key) { staged.put(key, null); return this; }

        public void apply() {
            for (Map.Entry<String, Object> e : staged.entrySet()) {
                if (e.getValue() == null) values.remove(e.getKey());
                else values.put(e.getKey(), e.getValue());
            }
            staged.clear();
        }
    }
}
