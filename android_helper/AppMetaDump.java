package anddelroot;

import android.app.ActivityThread;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.drawable.AdaptiveIconDrawable;
import android.graphics.drawable.Drawable;
import android.os.Looper;
import android.util.Base64;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.util.List;
import java.util.Locale;

/**
 * On-device metadata helper for 应用管家.
 *
 * Runs inside Android's app_process (started through the selected root command) and uses the real
 * PackageManager, so localized labels and launcher icons are resolved with the
 * phone's own resources. The generated JSON is written to the path in args[0].
 */
public final class AppMetaDump {
    private static final int ICON_SIZE = 96;

    private AppMetaDump() {
    }

    public static void main(String[] args) {
        String output = args.length > 0 ? args[0] : "/data/local/tmp/and_del_meta.json";
        try {
            Looper.prepareMainLooper();
            ActivityThread activityThread = ActivityThread.systemMain();
            Context context = activityThread.getSystemContext();
            PackageManager pm = context.getPackageManager();
            List<PackageInfo> packages = pm.getInstalledPackages(0);

            StringBuilder json = new StringBuilder(1024 * 1024);
            json.append("{\"ok\":true,\"locale\":\"");
            json.append(escape(Locale.getDefault().toString()));
            json.append("\",\"packages\":[");

            boolean first = true;
            for (int i = 0; i < packages.size(); i++) {
                PackageInfo info = packages.get(i);
                ApplicationInfo app = info.applicationInfo;
                if (info.packageName == null || app == null) {
                    continue;
                }
                String pkg = info.packageName;
                if (!first) {
                    json.append(',');
                }
                first = false;

                String label = "";
                try {
                    CharSequence value = pm.getApplicationLabel(app);
                    if (value != null) {
                        label = value.toString();
                    }
                } catch (Throwable ignored) {
                    try {
                        CharSequence value = app.loadLabel(pm);
                        if (value != null) {
                            label = value.toString();
                        }
                    } catch (Throwable ignoredAgain) {
                        label = "";
                    }
                }

                String icon = null;
                try {
                    Drawable drawable = pm.getApplicationIcon(app);
                    icon = renderIcon(drawable);
                } catch (Throwable ignored) {
                    try {
                        icon = renderIcon(app.loadIcon(pm));
                    } catch (Throwable ignoredAgain) {
                        icon = null;
                    }
                }

                int enabledSetting = 0;
                try {
                    enabledSetting = pm.getApplicationEnabledSetting(pkg);
                } catch (Throwable ignored) {
                    enabledSetting = 0;
                }

                long apkSize = 0L;
                try {
                    if (app.sourceDir != null) {
                        apkSize = new File(app.sourceDir).length();
                    }
                } catch (Throwable ignored) {
                    apkSize = 0L;
                }

                int permissionCount = 0;
                try {
                    if (info.requestedPermissions != null) {
                        permissionCount = info.requestedPermissions.length;
                    }
                } catch (Throwable ignored) {
                    permissionCount = 0;
                }

                boolean system = (app.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                        || (app.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;

                json.append("{\"package\":\"").append(escape(pkg)).append("\"");
                json.append(",\"label\":\"").append(escape(label)).append("\"");
                json.append(",\"version_name\":\"").append(escape(info.versionName == null ? "" : info.versionName)).append("\"");
                json.append(",\"version_code\":").append(info.versionCode);
                json.append(",\"uid\":").append(app.uid);
                json.append(",\"flags\":").append(app.flags);
                json.append(",\"is_system\":").append(system);
                json.append(",\"enabled\":").append(app.enabled);
                json.append(",\"enabled_setting\":").append(enabledSetting);
                json.append(",\"target_sdk\":").append(app.targetSdkVersion);
                json.append(",\"min_sdk\":").append(app.minSdkVersion);
                json.append(",\"install_time\":").append(info.firstInstallTime);
                json.append(",\"update_time\":").append(info.lastUpdateTime);
                json.append(",\"apk_path\":\"").append(escape(app.sourceDir == null ? "" : app.sourceDir)).append("\"");
                json.append(",\"data_dir\":\"").append(escape(app.dataDir == null ? "" : app.dataDir)).append("\"");
                json.append(",\"process\":\"").append(escape(app.processName == null ? "" : app.processName)).append("\"");
                json.append(",\"apk_size\":").append(apkSize);
                json.append(",\"permission_count\":").append(permissionCount);
                json.append(",\"icon\":");
                if (icon == null) {
                    json.append("null");
                } else {
                    json.append('"').append(icon).append('"');
                }
                json.append('}');
            }
            json.append("]}");
            writeFile(output, json.toString());
        } catch (Throwable error) {
            String message = error.getClass().getName() + ": " + String.valueOf(error.getMessage());
            try {
                writeFile(output, "{\"ok\":false,\"error\":\"" + escape(message) + "\"}");
            } catch (Throwable ignored) {
                // Nothing else can be reported if the output path is not writable.
            }
            System.exit(1);
        }
    }

    private static String renderIcon(Drawable drawable) {
        if (drawable == null) {
            return null;
        }
        try {
            Bitmap bitmap = Bitmap.createBitmap(ICON_SIZE, ICON_SIZE, Bitmap.Config.ARGB_8888);
            Canvas canvas = new Canvas(bitmap);
            Path clip = new Path();
            float radius = ICON_SIZE * 0.22f;
            clip.addRoundRect(new RectF(0f, 0f, (float) ICON_SIZE, (float) ICON_SIZE), radius, radius, Path.Direction.CW);
            canvas.clipPath(clip);
            // Adaptive icons draw their background layer over the clipped canvas.
            // A soft base avoids ugly transparency if a layer is missing.
            if (!(drawable instanceof AdaptiveIconDrawable)) {
                drawable.setBounds(0, 0, ICON_SIZE, ICON_SIZE);
            } else {
                drawable.setBounds(0, 0, ICON_SIZE, ICON_SIZE);
            }
            drawable.draw(canvas);
            ByteArrayOutputStream stream = new ByteArrayOutputStream(8192);
            if (!bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream)) {
                bitmap.recycle();
                return null;
            }
            byte[] png = stream.toByteArray();
            bitmap.recycle();
            if (png.length < 24) {
                return null;
            }
            return Base64.encodeToString(png, Base64.NO_WRAP);
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static void writeFile(String path, String text) throws Exception {
        FileOutputStream out = new FileOutputStream(path);
        try {
            out.write(text.getBytes("UTF-8"));
            out.flush();
        } finally {
            out.close();
        }
    }

    private static String escape(String value) {
        if (value == null) {
            return "";
        }
        StringBuilder out = new StringBuilder(value.length() + 8);
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"':
                    out.append("\\\"");
                    break;
                case '\\':
                    out.append("\\\\");
                    break;
                case '\n':
                    out.append("\\n");
                    break;
                case '\r':
                    out.append("\\r");
                    break;
                case '\t':
                    out.append("\\t");
                    break;
                default:
                    if (c < 0x20) {
                        out.append("\\u");
                        String hex = Integer.toHexString(c);
                        for (int j = hex.length(); j < 4; j++) {
                            out.append('0');
                        }
                        out.append(hex);
                    } else {
                        out.append(c);
                    }
            }
        }
        return out.toString();
    }
}
